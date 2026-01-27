#!/usr/bin/env bash
set -e

# Wait for Postgres to be available (check host:port)
DB_HOST=${DATABASE_HOST:-db}
DB_PORT=${DATABASE_PORT:-5432}
echo "Waiting for Postgres at ${DB_HOST}:${DB_PORT}..."
TRIES=0
until pg_isready -h "${DB_HOST}" -p "${DB_PORT}" >/dev/null 2>&1; do
  TRIES=$((TRIES+1))
  if [ "$TRIES" -ge 60 ]; then
    echo "Timed out waiting for Postgres after ${TRIES} seconds"
    exit 1
  fi
  sleep 1
done
echo "Postgres is ready"

# If DB is empty, the official Postgres image will run init scripts from /docker-entrypoint-initdb.d when it starts.

echo "Starting uvicorn..."
exec python -m uvicorn server:app --host 0.0.0.0 --port 8000
