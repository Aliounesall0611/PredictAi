#!/usr/bin/env bash

set -euo pipefail


ROOT_DIR="$(
    cd "$(
        dirname "${BASH_SOURCE[0]}"
    )/.."
    && pwd
)"


cd "${ROOT_DIR}"


export PREDICTAI_ENV_FILE=".env.production"


if [ ! -f ".env.production" ]; then

    echo ".env.production est introuvable."

    exit 1

fi


COMPOSE=(
    docker compose
    --env-file .env.production
    -f compose.prod.yml
    -f compose.observability.yml
    -f compose.deploy.yml
)


echo "=========================================="
echo " PredictAI Production Deployment"
echo "=========================================="


# ============================================================
# BACKUP AVANT DÉPLOIEMENT
# ============================================================


if "${COMPOSE[@]}" ps db \
    --status running \
    --quiet \
    | grep -q .
then

    echo "Backup avant déploiement..."

    ./deploy/backup.sh

fi


# ============================================================
# CODE
# ============================================================


echo "Mise à jour Git..."


git fetch origin


git pull \
    --ff-only


# ============================================================
# IMAGES
# ============================================================


echo "Téléchargement des images..."


"${COMPOSE[@]}" pull


echo "Construction PredictAI..."


"${COMPOSE[@]}" build \
    --pull


# ============================================================
# DÉPLOIEMENT
# ============================================================


echo "Démarrage des services..."


"${COMPOSE[@]}" up \
    -d \
    --remove-orphans


# ============================================================
# DJANGO CHECK
# ============================================================


echo "Django deployment check..."


"${COMPOSE[@]}" \
    exec \
    -T \
    web \
    python manage.py check \
    --deploy


# ============================================================
# HEALTH CHECK
# ============================================================


APP_DOMAIN="$(
    grep '^APP_DOMAIN=' \
        .env.production \
    | cut -d '=' -f 2-
)"


echo "Test HTTPS : ${APP_DOMAIN}"


for ATTEMPT in $(seq 1 30)
do

    if curl \
        --fail \
        --silent \
        --show-error \
        "https://${APP_DOMAIN}/health/live/" \
        > /dev/null
    then

        echo "PredictAI est disponible."

        break

    fi


    if [ "${ATTEMPT}" -eq 30 ]; then

        echo "Healthcheck PredictAI échoué."

        exit 1

    fi


    sleep 5

done


echo ""
echo "=========================================="
echo " Déploiement PredictAI terminé"
echo "=========================================="