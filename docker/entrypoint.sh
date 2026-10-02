#!/usr/bin/env bash

set -euo pipefail


echo "=========================================="
echo " PredictAI - démarrage du conteneur"
echo "=========================================="


# ============================================================
# ATTENTE POSTGRESQL
# ============================================================


if [ "${WAIT_FOR_DB:-1}" = "1" ]; then

    echo "Attente de PostgreSQL..."

    python <<'PY'
import os
import time

import psycopg


host = os.getenv(
    "POSTGRES_HOST",
    "db",
)

port = int(
    os.getenv(
        "POSTGRES_PORT",
        "5432",
    )
)

database = os.getenv(
    "POSTGRES_DB",
    "predictai",
)

user = os.getenv(
    "POSTGRES_USER",
    "predictai_user",
)

password = os.getenv(
    "POSTGRES_PASSWORD",
    "",
)


for attempt in range(1, 61):

    try:

        connection = psycopg.connect(
            host=host,
            port=port,
            dbname=database,
            user=user,
            password=password,
            connect_timeout=3,
        )

        connection.close()

        print(
            "PostgreSQL disponible."
        )

        break

    except Exception as exc:

        print(
            f"PostgreSQL indisponible "
            f"({attempt}/60) : {exc}"
        )

        time.sleep(2)

else:

    raise SystemExit(
        "PostgreSQL n'est pas disponible."
    )
PY

fi


# ============================================================
# ATTENTE REDIS
# ============================================================


if [ "${WAIT_FOR_REDIS:-1}" = "1" ]; then

    echo "Attente de Redis..."

    python <<'PY'
import os
import time

import redis


host = os.getenv(
    "REDIS_HOST",
    "redis",
)

port = int(
    os.getenv(
        "REDIS_PORT",
        "6379",
    )
)


for attempt in range(1, 61):

    try:

        client = redis.Redis(
            host=host,
            port=port,
            db=0,
            socket_connect_timeout=3,
        )

        client.ping()

        print(
            "Redis disponible."
        )

        break

    except Exception as exc:

        print(
            f"Redis indisponible "
            f"({attempt}/60) : {exc}"
        )

        time.sleep(2)

else:

    raise SystemExit(
        "Redis n'est pas disponible."
    )
PY

fi


# ============================================================
# MIGRATIONS
# ============================================================


if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then

    echo "Application des migrations..."

    python manage.py migrate \
        --noinput

fi


# ============================================================
# COLLECTSTATIC
# ============================================================


if [ "${RUN_COLLECTSTATIC:-0}" = "1" ]; then

    echo "Collecte des fichiers statiques..."

    python manage.py collectstatic \
        --noinput

fi


# ============================================================
# VÉRIFICATION DJANGO
# ============================================================


if [ "${RUN_DJANGO_CHECK:-1}" = "1" ]; then

    echo "Vérification Django..."

    python manage.py check

fi


# ============================================================
# COMMANDE FINALE
# ============================================================


echo "Démarrage : $*"

exec "$@"