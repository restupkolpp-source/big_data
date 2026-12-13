FROM python:3.11-slim AS build
COPY lab_06/requirements.txt /tmp/
RUN pip install --no-cache-dir --prefix=/install -r /tmp/requirements.txt && \
    find /install -type d -name __pycache__ -exec rm -rf {} +

FROM python:3.11-slim
COPY --from=build /install /usr/local
WORKDIR /app
COPY lab_05/risk.onnx lab_05/means.json lab_05/sample.csv ./
COPY lab_06/app/*.py ./
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001
CMD ["python", "serve.py"]
