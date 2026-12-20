FROM apache/spark:3.5.6

USER root

# Outils nécessaires à l'installation de Python
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        bzip2 \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Installer Miniforge
RUN curl -fL --connect-timeout 20 --retry 5 --retry-delay 5 \
    https://github.com/conda-forge/miniforge/releases/download/26.9.4-2/Miniforge3-Linux-x86_64.sh \
    -o /tmp/miniforge.sh \
    && bash /tmp/miniforge.sh -b -p /opt/conda \
    && rm /tmp/miniforge.sh

# Environnement Python 3.11 pour les Workers
RUN /opt/conda/bin/conda create -y \
    -p /opt/python311 \
    python=3.11 \
    && /opt/conda/bin/conda clean -afy

# Supprimer les éventuelles anciennes dépendances AWS/Hadoop
RUN rm -f /opt/spark/jars/aws-java-sdk-bundle-*.jar \
          /opt/spark/jars/hadoop-aws-*.jar

# Installer les versions compatibles avec Hadoop 3.3.4
RUN curl -fL --retry 5 --retry-delay 3 \
    https://repo.maven.apache.org/maven2/org/apache/hadoop/hadoop-aws/3.3.4/hadoop-aws-3.3.4.jar \
    -o /opt/spark/jars/hadoop-aws-3.3.4.jar \
    && curl -fL --retry 5 --retry-delay 3 \
    https://repo.maven.apache.org/maven2/com/amazonaws/aws-java-sdk-bundle/1.11.901/aws-java-sdk-bundle-1.11.901.jar \
    -o /opt/spark/jars/aws-java-sdk-bundle-1.11.901.jar

# Vérifier que la classe requise par S3A est présente
RUN /opt/conda/bin/python -c "import sys, zipfile; z=zipfile.ZipFile('/opt/spark/jars/aws-java-sdk-bundle-1.11.901.jar'); sys.exit(0 if 'com/amazonaws/services/s3/model/SelectObjectContentRequest.class' in z.namelist() else 1)"

# Permissions
RUN chown -R 185:0 /opt/conda /opt/python311 \
    && chown 185:0 \
        /opt/spark/jars/hadoop-aws-3.3.4.jar \
        /opt/spark/jars/aws-java-sdk-bundle-1.11.901.jar

# Configuration Python des Workers
ENV PYSPARK_PYTHON=/opt/python311/bin/python
ENV PATH="/opt/python311/bin:/opt/conda/bin:${PATH}"

RUN /opt/python311/bin/python --version

USER 185
