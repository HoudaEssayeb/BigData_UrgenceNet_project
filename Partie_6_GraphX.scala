// UrgenceNet.ma — Partie 6 : GraphX (Scala)
// Spark 3.5.6 / Scala 2.12
// Entrées produites par le notebook Partie_6_GraphFrames_GraphX_AUDIT_FINAL.ipynb

import org.apache.spark.graphx._
import org.apache.spark.rdd.RDD
import org.apache.spark.sql.functions._
import org.apache.spark.storage.StorageLevel

import spark.implicits._

// En spark-shell, la SparkSession "spark" et le SparkContext "sc" existent déjà.
// Ne pas redéclarer "val spark".
sc.setLogLevel("WARN")

require(
  sc.master == "spark://spark-master:7077",
  s"Master inattendu : ${sc.master}. Relancer spark-shell avec --master spark://spark-master:7077"
)

// -----------------------------------------------------------------------------
// 1. Configuration S3A — les variables doivent exister dans le conteneur driver.
// -----------------------------------------------------------------------------
val s3AccessKey = sys.env.getOrElse(
  "AWS_ACCESS_KEY_ID",
  throw new IllegalStateException("AWS_ACCESS_KEY_ID absent dans le conteneur spark-master.")
)
val s3SecretKey = sys.env.getOrElse(
  "AWS_SECRET_ACCESS_KEY",
  throw new IllegalStateException("AWS_SECRET_ACCESS_KEY absent dans le conteneur spark-master.")
)
val s3Endpoint = sys.env.getOrElse("S3_ENDPOINT", "http://seaweedfs:8333")
val s3Bucket = sys.env.getOrElse("S3_BUCKET", "lake")

val hconf = sc.hadoopConfiguration
hconf.set("fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
hconf.set("fs.s3a.endpoint", s3Endpoint)
hconf.set("fs.s3a.access.key", s3AccessKey)
hconf.set("fs.s3a.secret.key", s3SecretKey)
hconf.set("fs.s3a.path.style.access", "true")
hconf.set("fs.s3a.connection.ssl.enabled", "false")
hconf.set("fs.s3a.endpoint.region", "us-east-1")
hconf.set(
  "fs.s3a.aws.credentials.provider",
  "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider"
)
org.apache.hadoop.fs.FileSystem.closeAll()

val base = s"s3a://${s3Bucket}/gold/graph_analysis/"
val verticesPath = base + "graphx_input/vertices/"
val edgesPath = base + "graphx_input/weighted_edges/"
val output = base + "graphx_results/"

val lakePath = new org.apache.hadoop.fs.Path(s"s3a://${s3Bucket}/")
val fs = lakePath.getFileSystem(hconf)
require(fs.exists(lakePath), s"Bucket S3A inaccessible : s3a://${s3Bucket}/")

println(s"Spark : ${spark.version} | Master : ${sc.master}")
println(s"S3A endpoint : ${s3Endpoint} | Bucket : ${s3Bucket}")
println("Credentials S3A : présentes (valeurs masquées)")

// -----------------------------------------------------------------------------
// 2. Lecture et validation des entrées GraphX
// -----------------------------------------------------------------------------
val verticesDF = spark.read.parquet(verticesPath)
val edgesDF = spark.read.parquet(edgesPath)

val requiredVertexCols = Set("vertex_id", "facility_id", "name")
val requiredEdgeCols = Set("src", "dst", "weight")

val missingVertexCols = requiredVertexCols -- verticesDF.columns.toSet
val missingEdgeCols = requiredEdgeCols -- edgesDF.columns.toSet

require(missingVertexCols.isEmpty, s"Colonnes manquantes dans vertices : ${missingVertexCols.mkString(", ")}")
require(missingEdgeCols.isEmpty, s"Colonnes manquantes dans weighted_edges : ${missingEdgeCols.mkString(", ")}")

val hasHospitalGroup = verticesDF.columns.contains("hospital_group")
val hasIsChu = verticesDF.columns.contains("is_chu")

val verticesTyped = verticesDF.select(
  col("vertex_id").cast("long").as("vertex_id"),
  col("facility_id").cast("string").as("facility_id"),
  col("name").cast("string").as("name"),
  (if (hasHospitalGroup) col("hospital_group").cast("string") else lit(null).cast("string")).as("hospital_group"),
  (if (hasIsChu) col("is_chu").cast("boolean") else lit(null).cast("boolean")).as("is_chu")
)

val edgesTyped = edgesDF.select(
  col("src").cast("long").as("src"),
  col("dst").cast("long").as("dst"),
  col("weight").cast("long").as("weight")
)

val invalidVertexRows = verticesTyped.filter(
  col("vertex_id").isNull || col("facility_id").isNull || col("facility_id") === ""
).count()

val invalidEdgeRows = edgesTyped.filter(
  col("src").isNull || col("dst").isNull || col("weight").isNull || col("weight") <= 0
).count()

require(invalidVertexRows == 0, s"$invalidVertexRows ligne(s) invalide(s) dans vertices.")
require(invalidEdgeRows == 0, s"$invalidEdgeRows ligne(s) invalide(s) dans weighted_edges.")

val duplicateVertexIds = verticesTyped.groupBy("vertex_id").count().filter(col("count") > 1).count()
require(duplicateVertexIds == 0, s"Identifiants GraphX dupliqués : $duplicateVertexIds")

val duplicateDirectedEdges = edgesTyped.groupBy("src", "dst").count().filter(col("count") > 1).count()
require(duplicateDirectedEdges == 0, s"Arêtes src/dst dupliquées : $duplicateDirectedEdges")

val unknownSrc = edgesTyped.join(
  verticesTyped.select(col("vertex_id").alias("src")),
  Seq("src"),
  "left_anti"
).count()

val unknownDst = edgesTyped.join(
  verticesTyped.select(col("vertex_id").alias("dst")),
  Seq("dst"),
  "left_anti"
).count()

require(unknownSrc == 0 && unknownDst == 0,
  s"Extrémités inconnues : sources=$unknownSrc, destinations=$unknownDst")

println(s"Entrées validées : ${verticesTyped.count()} sommets | ${edgesTyped.count()} arêtes pondérées")

// -----------------------------------------------------------------------------
// 3. Construction du graphe GraphX
// -----------------------------------------------------------------------------
case class FacilityAttr(
  facilityId: String,
  name: String,
  hospitalGroup: Option[String],
  isChu: Option[Boolean]
)

val verticesRDD: RDD[(VertexId, FacilityAttr)] =
  verticesTyped.rdd.map { r =>
    val id = r.getLong(0)
    val facilityId = r.getString(1)
    val name = Option(r.getString(2)).getOrElse("")
    val group = if (r.isNullAt(3)) None else Option(r.getString(3))
    val chu = if (r.isNullAt(4)) None else Some(r.getBoolean(4))
    (id, FacilityAttr(facilityId, name, group, chu))
  }

val edgesRDD: RDD[Edge[Long]] =
  edgesTyped.rdd.map { r =>
    Edge(r.getLong(0), r.getLong(1), r.getLong(2))
  }

val graph: Graph[FacilityAttr, Long] =
  Graph(verticesRDD, edgesRDD).persist(StorageLevel.MEMORY_AND_DISK)

val vertexCount = graph.vertices.count()
val edgeCount = graph.edges.count()

println(s"GraphX vertices = $vertexCount")
println(s"GraphX weighted edges = $edgeCount")

// -----------------------------------------------------------------------------
// 4. Degrés entrants/sortants — nombre d'arêtes, pas somme des poids.
//     Cette définition est volontairement alignée avec la comparaison
//     GraphFrames du notebook : une arête par paire src/dst agrégée.
// -----------------------------------------------------------------------------
val inDegreesDF = graph.inDegrees.toDF("vertex_id", "gx_in_degree")
val outDegreesDF = graph.outDegrees.toDF("vertex_id", "gx_out_degree")

val degreeDF = verticesTyped
  .join(inDegreesDF, Seq("vertex_id"), "left")
  .join(outDegreesDF, Seq("vertex_id"), "left")
  .na.fill(0L, Seq("gx_in_degree", "gx_out_degree"))
  .select("facility_id", "vertex_id", "gx_in_degree", "gx_out_degree")

// -----------------------------------------------------------------------------
// 5. Composantes connexes
// -----------------------------------------------------------------------------
val cc = graph.connectedComponents()

val ccDF = cc.vertices
  .toDF("vertex_id", "component_id")
  .join(verticesTyped.select("vertex_id", "facility_id"), Seq("vertex_id"), "inner")

// -----------------------------------------------------------------------------
// 6. PageRank pondéré — implémentation personnalisée
//     Le poids d'une arête représente le nombre de visites distinctes.
//     Les contributions sont réparties proportionnellement aux poids sortants.
//     La masse des sommets pendants est redistribuée uniformément.
// -----------------------------------------------------------------------------
val damping = 0.85
val iterations = 10
val vertexCountSafe = math.max(vertexCount, 1L).toDouble

val weightedOut = graph.aggregateMessages[Double](
  ctx => ctx.sendToSrc(ctx.attr.toDouble),
  _ + _
)

var ranks: VertexRDD[Double] =
  graph.vertices.mapValues(_ => 1.0 / vertexCountSafe)

for (iteration <- 1 to iterations) {
  val rankedWithOut = graph
    .outerJoinVertices(ranks) { (_, _, rankOpt) =>
      rankOpt.getOrElse(1.0 / vertexCountSafe)
    }
    .outerJoinVertices(weightedOut) { (_, rank, outOpt) =>
      (rank, outOpt.getOrElse(0.0))
    }

  val contributions = rankedWithOut.aggregateMessages[Double](
    ctx => {
      val (rank, outWeight) = ctx.srcAttr
      if (outWeight > 0.0) {
        ctx.sendToDst(rank * ctx.attr.toDouble / outWeight)
      }
    },
    _ + _
  )

  val danglingMass = rankedWithOut.vertices
    .filter { case (_, (_, outWeight)) => outWeight == 0.0 }
    .map { case (_, (rank, _)) => rank }
    .sum()

  val baseRank =
    (1.0 - damping) / vertexCountSafe +
    damping * danglingMass / vertexCountSafe

  ranks = graph.vertices.leftJoin(contributions) { (_, _, contribOpt) =>
    baseRank + damping * contribOpt.getOrElse(0.0)
  }
}

val pageRankDF = ranks
  .toDF("vertex_id", "weighted_pagerank")
  .join(verticesTyped.select("vertex_id", "facility_id"), Seq("vertex_id"), "inner")

// -----------------------------------------------------------------------------
// 7. Exports Parquet et relecture de vérification
// -----------------------------------------------------------------------------
def writeAndVerify(df: org.apache.spark.sql.DataFrame, path: String, label: String): Long = {
  df.coalesce(1).write.mode("overwrite").parquet(path)
  val reloadedCount = spark.read.parquet(path).count()
  val originalCount = df.count()
  require(reloadedCount == originalCount,
    s"Vérification échouée pour $label : écrit=$originalCount, relu=$reloadedCount")
  println(s"[OK] $label : $reloadedCount lignes vérifiées -> $path")
  reloadedCount
}

writeAndVerify(degreeDF, output + "degrees/", "degrés GraphX")
writeAndVerify(ccDF, output + "connected_components/", "composantes connexes GraphX")
writeAndVerify(pageRankDF, output + "pagerank/", "PageRank pondéré")

println("Top weighted PageRank :")
pageRankDF.orderBy(desc("weighted_pagerank")).show(20, truncate = false)

println("Top degrés GraphX :")
degreeDF.orderBy(desc("gx_in_degree"), desc("gx_out_degree")).show(20, truncate = false)

println(s"GraphX terminé. Résultats disponibles sous $output")

graph.unpersist(blocking = false)
