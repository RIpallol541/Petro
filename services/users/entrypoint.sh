#!/bin/sh
set -e
cd /app/svc
export DATABASE_URL="${DATABASE_URL:-postgresql+psycopg2://users:users@users-db:5432/users}"
alembic upgrade head
exec "$@"
