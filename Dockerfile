FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOST=0.0.0.0 PORT=8000 OPENBLAS_NUM_THREADS=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py security.py ./
COPY model model
COPY utils utils
COPY web web
COPY data data
RUN useradd --no-create-home --uid 10001 app
USER app
EXPOSE 8000
HEALTHCHECK --start-period=60s CMD ["python", "-c", "import os,urllib.request;urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/healthz',timeout=4)"]
CMD ["python", "server.py"]
