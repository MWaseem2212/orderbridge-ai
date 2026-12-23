# syntax=docker/dockerfile:1.7

# ------------------------------------------------------------
# Builder stage: install locked production Python dependencies
# ------------------------------------------------------------
FROM python:3.12.16-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

COPY pyproject.toml uv.lock ./

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

COPY backend ./backend
COPY alembic ./alembic
COPY alembic.ini ./alembic.ini



# ------------------------------------------------------------
# Runtime stage: only production dependencies and application
# ------------------------------------------------------------
FROM python:3.12.16-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PATH=/app/.venv/bin:$PATH \
    PORT=8000 \
    PDF_STORAGE_DIR=/app/storage/purchase_orders

# Native libraries required by CPU-based PDF/OCR dependencies.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        libgl1 \
        libglib2.0-0 \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system app \
    && useradd --system --gid app --create-home --home-dir /home/app app \
    && mkdir -p /app/storage/purchase_orders \
    && chown -R app:app /app/storage

WORKDIR /app

COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --from=builder --chown=app:app /app/backend /app/backend
COPY --from=builder --chown=app:app /app/alembic /app/alembic
COPY --from=builder --chown=app:app /app/alembic.ini /app/alembic.ini

# Validate application imports in the final runtime environment.
RUN POSTGRES_PASSWORD=container-build-only-password \
    JWT_SECRET_KEY=container-build-only-jwt-secret-0123456789abcdef \
    /app/.venv/bin/python -c "from backend.main import app; assert '/health' in app.openapi()['paths'], 'Health endpoint missing from OpenAPI schema'"

USER app

EXPOSE 8000

# The API health endpoint does not require a database query.
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT', '8000') + '/health', timeout=3)"]

# One application process: Docling/OCR can be memory intensive.
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port \"${PORT:-8000}\" --proxy-headers"]