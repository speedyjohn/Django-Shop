FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential \
      libpq-dev \
      curl \
      netcat-openbsd \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# --------------------------------------------------------------------------- #
# Development stage
# --------------------------------------------------------------------------- #
FROM base AS development

COPY requirements/base.txt requirements/development.txt /app/requirements/
RUN pip install -r /app/requirements/development.txt

COPY . /app/
RUN chmod +x /app/docker/entrypoint.sh

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# --------------------------------------------------------------------------- #
# Production stage
# --------------------------------------------------------------------------- #
FROM base AS production

COPY requirements/base.txt requirements/production.txt /app/requirements/
RUN pip install -r /app/requirements/production.txt

COPY . /app/
RUN chmod +x /app/docker/entrypoint.sh

# Non-root user
RUN useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app
USER appuser

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "4", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
