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


COMPOSE=(
    docker compose
    --env-file .env.production
    -f compose.prod.yml
    -f compose.observability.yml
    -f compose.deploy.yml
)


if [ "$#" -ne 2 ]; then

    echo "Utilisation :"

    echo "./deploy/restore.sh predictai fichier.sql.gz"

    echo "./deploy/restore.sh mlflow fichier.sql.gz"

    echo "./deploy/restore.sh media fichier.tar.gz"

    exit 1

fi


TARGET="$1"

FILE="$2"


if [ ! -f "${FILE}" ]; then

    echo "Fichier introuvable : ${FILE}"

    exit 1

fi


echo ""
echo "ATTENTION"
echo "Cette opération peut remplacer des données."
echo ""
echo "Cible : ${TARGET}"
echo "Fichier : ${FILE}"
echo ""


read -r -p \
    "Tape RESTORE pour continuer : " \
    CONFIRMATION


if [ "${CONFIRMATION}" != "RESTORE" ]; then

    echo "Restauration annulée."

    exit 1

fi


case "${TARGET}" in

    predictai)

        gzip -dc "${FILE}" \
        | "${COMPOSE[@]}" \
            exec \
            -T \
            db \
            sh -c \
            'psql
                -v ON_ERROR_STOP=1
                -U "$POSTGRES_USER"
                -d "$POSTGRES_DB"'
        ;;


    mlflow)

        gzip -dc "${FILE}" \
        | "${COMPOSE[@]}" \
            exec \
            -T \
            db \
            sh -c \
            'psql
                -v ON_ERROR_STOP=1
                -U "$POSTGRES_USER"
                -d mlflow'
        ;;


    media)

        "${COMPOSE[@]}" \
            exec \
            -T \
            web \
            sh -c \
            'rm -rf /app/media/*
             tar -xzf - -C /app' \
            < "${FILE}"
        ;;


    *)

        echo "Cible inconnue : ${TARGET}"

        exit 1
        ;;

esac


echo "Restauration terminée."