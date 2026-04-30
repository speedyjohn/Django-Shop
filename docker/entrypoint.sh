#!/bin/bash
set -e

# Wait for Postgres if DATABASE_URL looks like postgres
if [[ "${DATABASE_URL:-}" == postgres* ]]; then
  echo "Waiting for PostgreSQL..."
  # crude parse of host:port from URL: postgres://user:pass@host:port/db
  host_port="${DATABASE_URL#*@}"
  host_port="${host_port%%/*}"
  host="${host_port%%:*}"
  port="${host_port##*:}"
  [[ "$host" == "$port" ]] && port=5432

  until nc -z "$host" "$port"; do
    echo "  postgres not ready at ${host}:${port} ..."
    sleep 1
  done
  echo "PostgreSQL is up."
fi

# Wait for Redis
if [[ -n "${REDIS_URL:-}" ]]; then
  echo "Waiting for Redis..."
  redis_host_port="${REDIS_URL#redis://}"
  redis_host_port="${redis_host_port%%/*}"
  redis_host="${redis_host_port%%:*}"
  redis_port="${redis_host_port##*:}"
  [[ "$redis_host" == "$redis_port" ]] && redis_port=6379

  until nc -z "$redis_host" "$redis_port"; do
    echo "  redis not ready at ${redis_host}:${redis_port} ..."
    sleep 1
  done
  echo "Redis is up."
fi

# Run migrations only when first arg is the web server
if [[ "$1" == "python" && "$2" == "manage.py" && "$3" == "runserver" ]] \
   || [[ "$1" == "gunicorn" ]]; then
  echo "Running migrations..."
  python manage.py migrate --noinput
  echo "Collecting static..."
  python manage.py collectstatic --noinput || true
fi

exec "$@"
