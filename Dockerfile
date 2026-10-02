# ============================================================
# PREDICTAI
# DOCKERFILE
# Python 3.13
# ============================================================


# ============================================================
# ÉTAPE 1 : BUILD DES DÉPENDANCES
# ============================================================

FROM python:3.13-slim AS builder


ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1


WORKDIR /app


RUN apt-get update \
    && apt-get install -y \
        --no-install-recommends \
        build-essential \
        gcc \
        libpq-dev \
    && rm -rf /var/lib/apt/lists/*


COPY requirements.txt /app/requirements.txt


RUN python -m pip install \
        --upgrade pip \
    && python -m pip wheel \
        --wheel-dir=/wheels \
        -r /app/requirements.txt


# ============================================================
# ÉTAPE 2 : IMAGE FINALE
# ============================================================

FROM python:3.13-slim AS runtime


ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app


WORKDIR /app


# ------------------------------------------------------------
# Dépendances système runtime
# ------------------------------------------------------------

RUN apt-get update \
    && apt-get install -y \
        --no-install-recommends \
        libpq5 \
        libgomp1 \
        curl \
    && rm -rf /var/lib/apt/lists/*


# ------------------------------------------------------------
# Utilisateur non-root
# ------------------------------------------------------------

RUN groupadd \
        --system \
        predictai \
    && useradd \
        --system \
        --gid predictai \
        --create-home \
        predictai


# ------------------------------------------------------------
# Installation Python
# ------------------------------------------------------------

COPY requirements.txt /app/requirements.txt

COPY --from=builder \
    /wheels \
    /wheels


RUN python -m pip install \
        --no-index \
        --find-links=/wheels \
        -r /app/requirements.txt \
    && rm -rf /wheels


# ------------------------------------------------------------
# Application
# ------------------------------------------------------------

COPY . /app


# ------------------------------------------------------------
# Répertoires persistants
# ------------------------------------------------------------

RUN mkdir -p \
        /app/staticfiles \
        /app/media \
        /mlflow/artifacts \
    && chown -R \
        predictai:predictai \
        /app \
        /mlflow


# ------------------------------------------------------------
# Entrypoint
# ------------------------------------------------------------

RUN chmod +x \
    /app/docker/entrypoint.sh


USER predictai


EXPOSE 8000


ENTRYPOINT [
    "/app/docker/entrypoint.sh"
]


CMD [
    "gunicorn",
    "config.wsgi:application",
    "--bind",
    "0.0.0.0:8000",
    "--workers",
    "3",
    "--threads",
    "2",
    "--timeout",
    "120",
    "--access-logfile",
    "-",
    "--error-logfile",
    "-"
]