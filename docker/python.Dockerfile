# Shared Python image for API, worker and bot.
FROM public.ecr.aws/docker/library/python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.13.1

WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY apps ./apps
COPY packages ./packages
COPY migrations ./migrations
COPY alembic.ini brokers.yaml ./
RUN uv sync --frozen --no-dev --all-packages

COPY deploy ./deploy

EXPOSE 8000
CMD ["uvicorn", "--factory", "smart_api.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
