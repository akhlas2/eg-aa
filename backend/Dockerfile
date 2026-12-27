FROM python:3.12-slim

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
# tzdata stellt die Zeitzonendaten für Europe/Vienna bereit.
RUN pip install --no-cache-dir -r backend/requirements.txt tzdata

COPY backend/*.py backend/passwortsperre.sha256 backend/
COPY frontend/index.html frontend/index.html

ARG APP_VERSION=1.0
ENV APP_VERSION=${APP_VERSION} PYTHONUNBUFFERED=1

# Nicht als root laufen
USER 10001
EXPOSE 8080
CMD ["uvicorn", "main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8080"]
