
FROM quay.io/jupyter/base-notebook:python-3.11

USER root

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        openjdk-17-jre-headless \
        curl && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

USER ${NB_UID}

RUN pip install --no-cache-dir \
    pyspark==3.5.6 \
    pandas \
    numpy \
    matplotlib \
    pyarrow

USER root

# Dépendances Hadoop S3A compatibles avec Hadoop 3.3.4
RUN curl -fL \
    https://repo.maven.apache.org/maven2/org/apache/hadoop/hadoop-aws/3.3.4/hadoop-aws-3.3.4.jar \
    -o /opt/conda/lib/python3.11/site-packages/pyspark/jars/hadoop-aws-3.3.4.jar \
    && curl -fL \
    https://repo.maven.apache.org/maven2/com/amazonaws/aws-java-sdk-bundle/1.11.102/aws-java-sdk-bundle-1.11.102.jar \
    -o /opt/conda/lib/python3.11/site-packages/pyspark/jars/aws-java-sdk-bundle-1.11.102.jar

RUN chown ${NB_UID}:${NB_GID} \
    /opt/conda/lib/python3.11/site-packages/pyspark/jars/hadoop-aws-3.3.4.jar \
    /opt/conda/lib/python3.11/site-packages/pyspark/jars/aws-java-sdk-bundle-1.11.102.jar

USER ${NB_UID}

WORKDIR /home/jovyan/work

EXPOSE 8888 4040 7078 7079

CMD ["start-notebook.py", "--ServerApp.ip=0.0.0.0"]
