#!/usr/bin/env bash

set -euo pipefail


# ============================================================
# PREDICTAI
# BACKUP PRODUCTION
# ============================================================


ROOT_DIR="$(
    cd "$(
        dirname "${BASH_SOURCE[0]}"
    )/.."
    && pwd
)"


cd "${ROOT_DIR}"


export PREDICTAI_ENV_FILE=".env.production"


BACKUP_ROOT="${ROOT_DIR}/backups"


TIMESTAMP="$(
    date +"%Y%m%d_%H%M%S"
)"


BACKUP_DIR="${
    BACKUP_ROOT
}/${TIMESTAMP}"


mkdir -p "${BACKUP_DIR}"


COMPOSE=(
    docker compose
    --env-file .env.production
    -f compose.prod.yml
    -f compose.observability.yml
    -f compose.deploy.yml
)


echo "=========================================="
echo " PredictAI Backup"
echo " ${TIMESTAMP}"
echo "=========================================="


# ============================================================
# POSTGRESQL PREDICTAI
# ============================================================


echo "Backup PostgreSQL PredictAI..."


"${COMPOSE[@]}" \
    exec \
    -T \
    db \
    sh -c \
    'pg_dump
        --clean
        --if-exists
        --no-owner
        -U "$POSTGRES_USER"
        -d "$POSTGRES_DB"' \
    | gzip \
    > "${BACKUP_DIR}/predictai.sql.gz"


# ============================================================
# POSTGRESQL MLFLOW
# ============================================================


echo "Backup PostgreSQL MLflow..."


"${COMPOSE[@]}" \
    exec \
    -T \
    db \
    sh -c \
    'pg_dump
        --clean
        --if-exists
        --no-owner
        -U "$POSTGRES_USER"
        -d mlflow' \
    | gzip \
    > "${BACKUP_DIR}/mlflow.sql.gz"


# ============================================================
# MEDIA
# ============================================================


echo "Backup des fichiers media..."


"${COMPOSE[@]}" \
    exec \
    -T \
    web \
    tar \
    -czf - \
    -C /app \
    media \
    > "${BACKUP_DIR}/media.tar.gz"


# ============================================================
# CHECKSUMS
# ============================================================


(
    cd "${BACKUP_DIR}"

    sha256sum \
        predictai.sql.gz \
        mlflow.sql.gz \
        media.tar.gz \
        > SHA256SUMS
)


# ============================================================
# RETENTION
# ============================================================


find "${BACKUP_ROOT}" \
    -mindepth 1 \
    -maxdepth 1 \
    -type d \
    -mtime +14 \
    -exec rm -rf {} \;


echo "Backup terminé :"

echo "${BACKUP_DIR}"