#!/bin/sh
set -e
cd /app/svc
export DATABASE_URL="${DATABASE_URL:-postgresql+psycopg2://payments:payments@payments-db:5432/payments}"
alembic upgrade head
exec "$@"
