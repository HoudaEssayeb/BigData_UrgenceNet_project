
FROM quay.io/jupyter/base-notebook:python-3.11

USER root

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    openjdk-17-jre-headless && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

USER ${NB_UID}

RUN pip install --no-cache-dir \
    pyspark==3.5.6 \
    pandas \
    numpy \
    matplotlib \
    pyarrow

WORKDIR /home/jovyan/work

EXPOSE 8888 4040 7078 7079

CMD ["start-notebook.py", "--ServerApp.ip=0.0.0.0"]
