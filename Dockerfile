FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VISION_HOSTED_WEB=true \
    VISION_DATA_DIR=/tmp/vision-data

WORKDIR /app

COPY ["Vision/main folder/requirements-web.txt", "/tmp/requirements.txt"]
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY ["Vision/main folder", "/app/Vision/main folder"]
COPY ["Vision/templates", "/app/Vision/templates"]

WORKDIR "/app/Vision/main folder"

EXPOSE 10000
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 4 --timeout 180 main:app"]
