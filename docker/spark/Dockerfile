
FROM apache/spark:3.5.6

USER root

# Installer Python 3.11 sur Ubuntu 20.04
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        software-properties-common \
        ca-certificates \
    && add-apt-repository -y ppa:deadsnakes/ppa \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        python3.11 \
        python3.11-venv \
    && rm -rf /var/lib/apt/lists/*

# Interpréteur utilisé par les workers PySpark
ENV PYSPARK_PYTHON=/usr/bin/python3.11

USER 185
