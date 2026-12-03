# Pipeline + API image. GitHub Actions runs the pipeline in it; docker compose uses it for local dev.
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 YTGEN_ENV_FILES=""
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core tzdata \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app

# Dependencies first (cached until pyproject.toml changes).
COPY pyproject.toml ./
RUN mkdir -p ytgen app && touch ytgen/__init__.py app/__init__.py \
 && pip install ".[pipeline]" && pip uninstall -y ytgen

COPY . .
RUN pip install --no-deps . && mkdir -p /app/work
ENV WORK_DIR=/app/work YTGEN_HOME=/app
ENTRYPOINT ["ytgen"]
CMD ["--help"]
