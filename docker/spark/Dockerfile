
FROM apache/spark:3.5.6

USER root

# Installer Python 3.11 sur Ubuntu 20.04
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        software-properties-common \
        ca-certificates \
        curl \
    && add-apt-repository -y ppa:deadsnakes/ppa \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        python3.11 \
        python3.11-venv \
    && rm -rf /var/lib/apt/lists/*

# Dépendances Hadoop S3A compatibles avec Hadoop 3.3.4
RUN curl -fL \
    https://repo.maven.apache.org/maven2/org/apache/hadoop/hadoop-aws/3.3.4/hadoop-aws-3.3.4.jar \
    -o /opt/spark/jars/hadoop-aws-3.3.4.jar \
    && curl -fL \
    https://repo.maven.apache.org/maven2/com/amazonaws/aws-java-sdk-bundle/1.11.102/aws-java-sdk-bundle-1.11.102.jar \
    -o /opt/spark/jars/aws-java-sdk-bundle-1.11.102.jar

# Interpréteur utilisé par les workers PySpark
ENV PYSPARK_PYTHON=/usr/bin/python3.11

USER 185
