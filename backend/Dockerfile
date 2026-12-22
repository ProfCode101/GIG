FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /code

COPY requirements.txt .
RUN pip install -r requirements.txt

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-ben \
        tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

COPY alembic.ini .
COPY migrations ./migrations
COPY app ./app

EXPOSE 8000

# Hosts like Render/Railway inject $PORT; fall back to 8000 locally.
# Apply pending migrations first, so a deploy never runs new code against an old schema.
# (docker-compose.yml overrides this command and runs migrations in its own "migrate" service.)
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
