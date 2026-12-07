FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv
COPY requirements.txt ./
# Models are exported to ONNX and run with onnxruntime (in requirements.txt); PyTorch is not needed in production.
RUN pip install -r requirements.txt
COPY app ./app
COPY model_store ./model_store
RUN useradd --create-home api && chown -R api /srv
USER api
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
