FROM python:3.14-slim

WORKDIR /app

COPY Backend/requirements.txt ./Backend/requirements.txt

RUN pip install --no-cache-dir -r Backend/requirements.txt

COPY Backend/ ./Backend/
COPY model/ ./model/
COPY data/ ./data/
COPY utils/ ./utils/

EXPOSE 8000

CMD ["uvicorn", "Backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
