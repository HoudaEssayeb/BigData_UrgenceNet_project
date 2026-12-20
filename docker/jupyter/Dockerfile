FROM quay.io/jupyter/base-notebook:python-3.11

USER root

# Installer Java 17
RUN for attempt in 1 2 3 4 5; do \
        if apt-get update; then break; fi; \
        if [ "$attempt" -eq 5 ]; then exit 1; fi; \
        sleep 10; \
    done \
    && apt-get install -y --no-install-recommends \
        openjdk-17-jre-headless \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

USER ${NB_UID}

# Environnement Python
RUN pip install --no-cache-dir \
    pyspark==3.5.6 \
    pandas \
    numpy \
    matplotlib \
    pyarrow

USER root

# Répertoire des JARs PySpark
ENV PYSPARK_JARS_DIR=/opt/conda/lib/python3.11/site-packages/pyspark/jars

# Supprimer les éventuelles anciennes dépendances AWS/Hadoop
RUN rm -f ${PYSPARK_JARS_DIR}/aws-java-sdk-bundle-*.jar \
          ${PYSPARK_JARS_DIR}/hadoop-aws-*.jar

# Installer les versions compatibles avec Hadoop 3.3.4
RUN /opt/conda/bin/python -c "import urllib.request; urllib.request.urlretrieve('https://repo.maven.apache.org/maven2/org/apache/hadoop/hadoop-aws/3.3.4/hadoop-aws-3.3.4.jar', '${PYSPARK_JARS_DIR}/hadoop-aws-3.3.4.jar')" \
    && /opt/conda/bin/python -c "import urllib.request; urllib.request.urlretrieve('https://repo.maven.apache.org/maven2/com/amazonaws/aws-java-sdk-bundle/1.11.901/aws-java-sdk-bundle-1.11.901.jar', '${PYSPARK_JARS_DIR}/aws-java-sdk-bundle-1.11.901.jar')"

RUN /opt/conda/bin/python -c "import sys, zipfile; z=zipfile.ZipFile('${PYSPARK_JARS_DIR}/aws-java-sdk-bundle-1.11.901.jar'); sys.exit(0 if 'com/amazonaws/services/s3/model/SelectObjectContentRequest.class' in z.namelist() else 1)"

# Permissions
RUN chown ${NB_UID}:${NB_GID} \
    ${PYSPARK_JARS_DIR}/hadoop-aws-3.3.4.jar \
    ${PYSPARK_JARS_DIR}/aws-java-sdk-bundle-1.11.901.jar

USER ${NB_UID}

WORKDIR /home/jovyan/work

EXPOSE 8888 4040 7078 7079

CMD ["start-notebook.py", "--ServerApp.ip=0.0.0.0"]
