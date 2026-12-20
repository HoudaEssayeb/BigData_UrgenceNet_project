Étape 1 — Reconstruire les deux images
Tu as maintenant les deux Dockerfiles corrigés :
- docker/spark/Dockerfile
- docker/jupyter/Dockerfile
Depuis la racine UrgenceNet-BigData, exécute :

docker compose build --no-cache spark-master
docker compose build --no-cache jupyter


Cette commande reconstruit :
- l'image Spark partagée par le Master et les deux Workers ;
- l'image Jupyter avec ses propres dépendances PySpark.
Attends que les deux constructions se terminent correctement.

Étape 2 — Vérifier les JARs dans les nouvelles images

docker compose run --rm --no-deps --entrypoint bash jupyter -lc "ls -lh /opt/conda/lib/python3.11/site-packages/pyspark/jars/*aws*"


docker compose run --rm --no-deps --entrypoint bash spark-master -lc "ls -lh /opt/spark/jars/*aws*"


Résultat attendu dans les deux images :
aws-java-sdk-bundle-1.11.901.jar
hadoop-aws-3.3.4.jar


Étape 3 — Recréer les conteneurs
Si les vérifications sont bonnes :

docker compose up -d --force-recreate spark-master spark-worker-1 spark-worker-2 jupyter


Puis :

docker compose ps



pour liberer stockage :

-a : all (a eviter)
// docker builder prune -af

docker builder prune -f
docker image prune -f