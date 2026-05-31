#!/bin/sh
set -e
cd /app/svc
export DATABASE_URL="${DATABASE_URL:-postgresql+psycopg2://orders:orders@orders-db:5432/orders}"
alembic upgrade head
exec "$@"
