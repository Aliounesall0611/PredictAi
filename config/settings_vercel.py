from __future__ import annotations

import os
from pathlib import Path

import dj_database_url

from .settings import *  # noqa: F401,F403


# ============================================================
# PREDICTAI - CONFIGURATION VERCEL
# ============================================================


DEBUG = False

PREDICTAI_ENV = "production"

IS_PRODUCTION = True


# ============================================================
# HOSTS VERCEL
# ============================================================


ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
    ".vercel.app",
]


def _add_vercel_host(
    environment_name: str,
):
    host = (
        os.getenv(
            environment_name,
            "",
        )
        .strip()
    )

    if (
        host
        and host not in ALLOWED_HOSTS
    ):
        ALLOWED_HOSTS.append(
            host
        )


_add_vercel_host(
    "VERCEL_URL"
)

_add_vercel_host(
    "VERCEL_BRANCH_URL"
)

_add_vercel_host(
    "VERCEL_PROJECT_PRODUCTION_URL"
)


APP_DOMAIN = (
    os.getenv(
        "APP_DOMAIN",
        "",
    )
    .strip()
)


if (
    APP_DOMAIN
    and APP_DOMAIN
    not in ALLOWED_HOSTS
):
    ALLOWED_HOSTS.append(
        APP_DOMAIN
    )


# ============================================================
# CSRF
# ============================================================


CSRF_TRUSTED_ORIGINS = [
    "https://*.vercel.app",
]


def _add_csrf_origin(
    host: str,
):
    if not host:
        return

    origin = (
        f"https://{host}"
    )

    if (
        origin
        not in CSRF_TRUSTED_ORIGINS
    ):
        CSRF_TRUSTED_ORIGINS.append(
            origin
        )


_add_csrf_origin(
    os.getenv(
        "VERCEL_URL",
        "",
    ).strip()
)

_add_csrf_origin(
    os.getenv(
        "VERCEL_BRANCH_URL",
        "",
    ).strip()
)

_add_csrf_origin(
    os.getenv(
        "VERCEL_PROJECT_PRODUCTION_URL",
        "",
    ).strip()
)

_add_csrf_origin(
    APP_DOMAIN
)


# ============================================================
# HTTPS
# ============================================================


# Vercel termine déjà TLS devant Django.
SECURE_SSL_REDIRECT = False


SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO",
    "https",
)


SESSION_COOKIE_SECURE = True

CSRF_COOKIE_SECURE = True

SESSION_COOKIE_HTTPONLY = True

SESSION_COOKIE_SAMESITE = "Lax"

CSRF_COOKIE_SAMESITE = "Lax"


SECURE_CONTENT_TYPE_NOSNIFF = True

SECURE_REFERRER_POLICY = (
    "strict-origin-when-cross-origin"
)

SECURE_CROSS_ORIGIN_OPENER_POLICY = (
    "same-origin"
)

X_FRAME_OPTIONS = "DENY"


SECURE_HSTS_SECONDS = (
    31536000
)

SECURE_HSTS_INCLUDE_SUBDOMAINS = False

SECURE_HSTS_PRELOAD = False


# ============================================================
# POSTGRESQL
# ============================================================
#
# Vercel + Neon injecteront DATABASE_URL.
# ============================================================


DATABASE_URL = (
    os.getenv(
        "DATABASE_URL",
        "",
    )
    .strip()
)


if not DATABASE_URL:
    raise RuntimeError(
        (
            "DATABASE_URL est obligatoire "
            "sur Vercel. Connecte une base "
            "PostgreSQL Neon au projet."
        )
    )


DATABASES = {
    "default": (
        dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=0,
            conn_health_checks=False,
            ssl_require=True,
        )
    )
}


# On conserve l'instrumentation
# django-prometheus déjà utilisée
# par PredictAI.

DATABASES[
    "default"
][
    "ENGINE"
] = (
    "django_prometheus."
    "db.backends.postgresql"
)


# Recommandé avec les poolers
# PostgreSQL serverless.

DATABASES[
    "default"
][
    "DISABLE_SERVER_SIDE_CURSORS"
] = True


# ============================================================
# STATIC
# ============================================================


STATIC_URL = "/static/"


STATIC_ROOT = (
    BASE_DIR
    / "staticfiles"
)


# ============================================================
# MEDIA / FILESYSTEM VERCEL
# ============================================================
#
# Les Functions Vercel ne peuvent écrire
# durablement que dans /tmp.
# ============================================================


MEDIA_URL = "/media/"


MEDIA_ROOT = Path(
    "/tmp/predictai-media"
)


MEDIA_ROOT.mkdir(
    parents=True,
    exist_ok=True,
)


# ============================================================
# UPLOADS
# ============================================================
#
# Limite Vercel :
# requête HTTP ~4.5 Mo.
#
# Le Batch PredictAI est déjà limité à 2 Mo.
# ============================================================


PREDICTAI_MAX_REQUEST_MB = 4


PREDICTAI_MAX_REQUEST_BYTES = (
    4
    * 1024
    * 1024
)


DATA_UPLOAD_MAX_MEMORY_SIZE = (
    4
    * 1024
    * 1024
)


FILE_UPLOAD_MAX_MEMORY_SIZE = (
    2
    * 1024
    * 1024
)


# ============================================================
# CACHE
# ============================================================
#
# Pour le premier déploiement :
# pas besoin de Redis.
#
# Le cache est local à chaque Function.
# ============================================================


PREDICTAI_CACHE_BACKEND = (
    "locmem"
)


CACHES = {
    "default": {
        "BACKEND": (
            "django_prometheus."
            "cache.backends.locmem."
            "LocMemCache"
        ),

        "LOCATION": (
            "predictai-vercel-cache"
        ),

        "TIMEOUT": 300,

        "KEY_PREFIX": (
            "predictai-vercel"
        ),
    }
}


# ============================================================
# RATE LIMIT
# ============================================================
#
# LocMem n'est pas partagé entre
# toutes les Functions Vercel.
#
# On le désactive donc ici plutôt
# que de prétendre avoir un rate-limit global.
# ============================================================


PREDICTAI_RATE_LIMIT_ENABLED = False


# ============================================================
# CELERY
# ============================================================
#
# Aucun worker permanent Celery sur Vercel.
#
# .delay() exécutera immédiatement
# la tâche dans la Function courante.
# ============================================================


CELERY_TASK_ALWAYS_EAGER = True


CELERY_TASK_EAGER_PROPAGATES = True


CELERY_BROKER_URL = (
    "memory://"
)


CELERY_RESULT_BACKEND = (
    "cache+memory://"
)


CELERY_WORKER_SEND_TASK_EVENTS = False


CELERY_TASK_SEND_SENT_EVENT = False


# ============================================================
# MACHINE LEARNING
# ============================================================
#
# Le dépôt contient actuellement :
#
# artifacts/models/predictai_churn_v1.joblib
#
# Le modèle actif est utilisé localement
# dans la Function Vercel.
# ============================================================


PREDICTAI_MODEL_SOURCE = (
    "local"
)


PREDICTAI_MLFLOW_FALLBACK_TO_LOCAL = True


# ============================================================
# MLOPS
# ============================================================
#
# Pas de serveur MLflow permanent
# dans Vercel.
# ============================================================


PREDICTAI_ENABLE_MLOPS = False


# ============================================================
# PROMETHEUS
# ============================================================
#
# Le stack Docker Prometheus/Grafana/Loki
# n'existe pas sur Vercel.
#
# L'endpoint /metrics sera masqué.
# ============================================================


PREDICTAI_ENABLE_METRICS = False


PROMETHEUS_EXPORT_MIGRATIONS = False


# ============================================================
# LOGGING
# ============================================================


# ============================================================
# LOGGING VERCEL
# ============================================================


_ALLOWED_LOG_LEVELS = {
    "DEBUG",
    "INFO",
    "WARNING",
    "ERROR",
    "CRITICAL",
}


_raw_vercel_log_level = (
    os.getenv(
        "LOG_LEVEL",
        "INFO",
    )
    .strip()
    .upper()
)


LOG_LEVEL = (
    _raw_vercel_log_level
    if _raw_vercel_log_level
    in _ALLOWED_LOG_LEVELS
    else "INFO"
)


LOGGING[
    "root"
][
    "level"
] = LOG_LEVEL


for logger_name in (
    "apps",
    "celery",
):
    if (
        logger_name
        in LOGGING[
            "loggers"
        ]
    ):
        LOGGING[
            "loggers"
        ][
            logger_name
        ][
            "level"
        ] = LOG_LEVEL