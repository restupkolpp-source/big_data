FROM apache/spark:3.5.5-python3
USER root
WORKDIR /app
COPY jars.py .
RUN python3 jars.py
RUN pip install --no-cache-dir redis==5.2.1 numpy==1.24.4 onnxruntime==1.16.3
COPY *.py *.onnx *.json ./
ENV SPARK_LOCAL_IP=127.0.0.1 PYTHONUNBUFFERED=1
ENTRYPOINT ["/opt/spark/bin/spark-submit","--master","local[2]","stream.py"]
