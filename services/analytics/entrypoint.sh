#!/bin/sh
set -e
cd /app/svc
export DATABASE_URL="${DATABASE_URL:-postgresql+psycopg2://analytics:analytics@analytics-db:5432/analytics}"
alembic upgrade head
exec "$@"
