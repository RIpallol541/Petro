FROM python:3.11-slim

WORKDIR /app
ENV PYTHONPATH=/app:/app/svc
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

# Context is repo root: libs and service files copied by docker-compose/build
COPY libs /app/libs
COPY services/users/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY services/users /app/svc
WORKDIR /app/svc

# Run migrations then uvicorn (no entrypoint script to avoid Windows CRLF issues)
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
