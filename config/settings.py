import os
import tempfile
from pathlib import Path

from celery.schedules import crontab
from decouple import Csv, config


# ============================================================
# BASE
# ============================================================


BASE_DIR = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)


# ============================================================
# OUTILS ENVIRONNEMENT
# ============================================================


_SECRET_PLACEHOLDERS = {
    "[SENSITIVE]",
    "[REDACTED]",
}


def clean_env_value(
    value,
):
    if value is None:
        return ""

    value = str(
        value
    ).strip()

    if (
        value
        in _SECRET_PLACEHOLDERS
    ):
        return ""

    return value


def first_config(
    *names,
    default="",
):
    """
    Retourne la première variable définie
    et exploitable.

    Permet notamment de supporter :

    - DATABASE_URL
    - POSTGRES_URL
    - DATABASE_URL_UNPOOLED
    - POSTGRES_URL_NON_POOLING

    sans accepter les placeholders
    [SENSITIVE] / [REDACTED].
    """

    for name in names:

        value = clean_env_value(
            config(
                name,
                default="",
            )
        )

        if value:
            return value

    return default


# ============================================================
# VERCEL
# ============================================================


IS_VERCEL = (
    os.environ.get(
        "VERCEL",
        "",
    )
    == "1"
    or bool(
        os.environ.get(
            "VERCEL_ENV"
        )
    )
)


VERCEL_ENV = (
    os.environ.get(
        "VERCEL_ENV",
        "",
    )
    .strip()
    .lower()
)


VERCEL_URL = (
    os.environ.get(
        "VERCEL_URL",
        "",
    )
    .strip()
)


VERCEL_PROJECT_PRODUCTION_URL = (
    os.environ.get(
        "VERCEL_PROJECT_PRODUCTION_URL",
        "",
    )
    .strip()
)


# ============================================================
# SÉCURITÉ DE BASE
# ============================================================


SECRET_KEY = clean_env_value(
    config(
        "SECRET_KEY",
        default="",
    )
)


if not SECRET_KEY:
    raise RuntimeError(
        (
            "SECRET_KEY n'est pas configurée. "
            "Ajoute-la dans .env en local ou "
            "dans les Environment Variables "
            "Vercel."
        )
    )


DEBUG = config(
    "DEBUG",
    default=False,
    cast=bool,
)


# ============================================================
# ENVIRONNEMENT PREDICTAI
# ============================================================


PREDICTAI_ENV = (
    config(
        "PREDICTAI_ENV",
        default=(
            "production"
            if IS_VERCEL
            else "development"
        ),
    )
    .strip()
    .lower()
)


IS_PRODUCTION = (
    PREDICTAI_ENV
    == "production"
)


# ============================================================
# ALLOWED HOSTS
# ============================================================


ALLOWED_HOSTS = list(
    config(
        "ALLOWED_HOSTS",
        default=(
            "127.0.0.1,"
            "localhost"
        ),
        cast=Csv(),
    )
)


def append_allowed_host(
    host,
):
    host = clean_env_value(
        host
    )

    if (
        host
        and host
        not in ALLOWED_HOSTS
    ):
        ALLOWED_HOSTS.append(
            host
        )


if IS_VERCEL:

    append_allowed_host(
        VERCEL_URL
    )

    append_allowed_host(
        VERCEL_PROJECT_PRODUCTION_URL
    )

    # Django accepte une valeur commençant
    # par "." pour autoriser les sous-domaines.
    append_allowed_host(
        ".vercel.app"
    )


# ============================================================
# SÉCURITÉ HTTP
# ============================================================


SECURE_SSL_REDIRECT = config(
    "SECURE_SSL_REDIRECT",
    default=IS_PRODUCTION,
    cast=bool,
)


SESSION_COOKIE_SECURE = config(
    "SESSION_COOKIE_SECURE",
    default=IS_PRODUCTION,
    cast=bool,
)


CSRF_COOKIE_SECURE = config(
    "CSRF_COOKIE_SECURE",
    default=IS_PRODUCTION,
    cast=bool,
)


SESSION_COOKIE_HTTPONLY = True


SESSION_COOKIE_SAMESITE = (
    "Lax"
)


CSRF_COOKIE_SAMESITE = (
    "Lax"
)


SECURE_CONTENT_TYPE_NOSNIFF = True


SECURE_REFERRER_POLICY = (
    "strict-origin-when-cross-origin"
)


SECURE_CROSS_ORIGIN_OPENER_POLICY = (
    "same-origin"
)


X_FRAME_OPTIONS = (
    "DENY"
)


# ============================================================
# ENDPOINTS INTERNES
# ============================================================


SECURE_REDIRECT_EXEMPT = [
    r"^health/live/$",
    r"^health/ready/$",
    r"^metrics/$",
]


# ============================================================
# HSTS
# ============================================================


SECURE_HSTS_SECONDS = config(
    "SECURE_HSTS_SECONDS",
    default=(
        31536000
        if IS_PRODUCTION
        else 0
    ),
    cast=int,
)


SECURE_HSTS_INCLUDE_SUBDOMAINS = (
    config(
        (
            "SECURE_HSTS_"
            "INCLUDE_SUBDOMAINS"
        ),
        default=False,
        cast=bool,
    )
)


SECURE_HSTS_PRELOAD = config(
    "SECURE_HSTS_PRELOAD",
    default=False,
    cast=bool,
)


# ============================================================
# CSRF
# ============================================================


CSRF_TRUSTED_ORIGINS = [
    origin
    for origin
    in config(
        "CSRF_TRUSTED_ORIGINS",
        default="",
        cast=Csv(),
    )
    if origin
]


def append_csrf_origin(
    origin,
):
    if (
        origin
        and origin
        not in CSRF_TRUSTED_ORIGINS
    ):
        CSRF_TRUSTED_ORIGINS.append(
            origin
        )


if IS_VERCEL:

    append_csrf_origin(
        "https://*.vercel.app"
    )

    if VERCEL_URL:
        append_csrf_origin(
            f"https://{VERCEL_URL}"
        )

    if VERCEL_PROJECT_PRODUCTION_URL:
        append_csrf_origin(
            (
                "https://"
                f"{VERCEL_PROJECT_PRODUCTION_URL}"
            )
        )


# ============================================================
# REVERSE PROXY
# ============================================================


PREDICTAI_TRUST_PROXY_HEADERS = (
    config(
        (
            "PREDICTAI_TRUST_"
            "PROXY_HEADERS"
        ),
        default=IS_VERCEL,
        cast=bool,
    )
)


if PREDICTAI_TRUST_PROXY_HEADERS:

    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO",
        "https",
    )


# ============================================================
# APPLICATIONS
# ============================================================


DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]


THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework.authtoken",
    "django_prometheus",
    "drf_spectacular",
]


LOCAL_APPS = [
    "apps.core.apps.CoreConfig",
    "apps.accounts.apps.AccountsConfig",
    "apps.predictions.apps.PredictionsConfig",
    "apps.dashboard.apps.DashboardConfig",
    "apps.ml_engine.apps.MlEngineConfig",
    (
        "apps.notifications.apps."
        "NotificationsConfig"
    ),
    "apps.mlops.apps.MLOpsConfig",
    (
        "apps.monitoring.apps."
        "MonitoringConfig"
    ),
]


INSTALLED_APPS = (
    DJANGO_APPS
    + THIRD_PARTY_APPS
    + LOCAL_APPS
)


# ============================================================
# USER
# ============================================================


AUTH_USER_MODEL = (
    "accounts.User"
)


# ============================================================
# MIDDLEWARE
# ============================================================


MIDDLEWARE = [
    (
        "django_prometheus.middleware."
        "PrometheusBeforeMiddleware"
    ),

    (
        "django.middleware.security."
        "SecurityMiddleware"
    ),

    (
        "whitenoise.middleware."
        "WhiteNoiseMiddleware"
    ),

    (
        "django.middleware.gzip."
        "GZipMiddleware"
    ),

    (
        "apps.core.security_middleware."
        "PredictAISecurityHeadersMiddleware"
    ),

    (
        "django.contrib.sessions.middleware."
        "SessionMiddleware"
    ),

    (
        "django.middleware.common."
        "CommonMiddleware"
    ),

    (
        "django.middleware.http."
        "ConditionalGetMiddleware"
    ),

    (
        "apps.core.security_middleware."
        "RequestSizeLimitMiddleware"
    ),

    (
        "django.middleware.csrf."
        "CsrfViewMiddleware"
    ),

    (
        "django.contrib.auth.middleware."
        "AuthenticationMiddleware"
    ),

    (
        "apps.core.security_middleware."
        "PredictAIRateLimitMiddleware"
    ),

    (
        "apps.core.middleware."
        "PrivateNoCacheMiddleware"
    ),

    (
        "django.contrib.messages.middleware."
        "MessageMiddleware"
    ),

    (
        "django.middleware.clickjacking."
        "XFrameOptionsMiddleware"
    ),

    (
        "django_prometheus.middleware."
        "PrometheusAfterMiddleware"
    ),
]


# ============================================================
# URL / WSGI
# ============================================================


ROOT_URLCONF = (
    "config.urls"
)


WSGI_APPLICATION = (
    "config.wsgi.application"
)


# ============================================================
# TEMPLATES
# ============================================================


TEMPLATES = [
    {
        "BACKEND": (
            "django.template.backends."
            "django.DjangoTemplates"
        ),

        "DIRS": [
            BASE_DIR
            / "templates",
        ],

        "APP_DIRS": True,

        "OPTIONS": {
            "context_processors": [
                (
                    "django.template."
                    "context_processors.request"
                ),
                (
                    "django.contrib.auth."
                    "context_processors.auth"
                ),
                (
                    "django.contrib.messages."
                    "context_processors.messages"
                ),
            ],
        },
    },
]


# ============================================================
# POSTGRESQL
# ============================================================
#
# Ordre utilisé :
#
# 1. PREDICTAI_DATABASE_URL
#    -> override manuel local
#
# 2. DATABASE_URL
#    -> Vercel / Neon
#
# 3. POSTGRES_URL
#
# 4. DATABASE_URL_UNPOOLED
#
# 5. POSTGRES_URL_NON_POOLING
#
# 6. POSTGRES_* classiques
# ============================================================


DATABASE_CONNECTION_URL = (
    first_config(
        "PREDICTAI_DATABASE_URL",
        "DATABASE_URL",
        "POSTGRES_URL",
        "DATABASE_URL_UNPOOLED",
        "POSTGRES_URL_NON_POOLING",
        default="",
    )
)


POSTGRES_CONN_MAX_AGE = config(
    "POSTGRES_CONN_MAX_AGE",
    default=(
        0
        if IS_VERCEL
        else (
            60
            if IS_PRODUCTION
            else 0
        )
    ),
    cast=int,
)


if DATABASE_CONNECTION_URL:

    try:
        import dj_database_url

    except ImportError as exc:
        raise RuntimeError(
            (
                "DATABASE_URL est définie mais "
                "dj-database-url n'est pas installé. "
                "Installe dj-database-url==3.1.2."
            )
        ) from exc


    database_config = (
        dj_database_url.parse(
            DATABASE_CONNECTION_URL,

            conn_max_age=(
                0
                if IS_VERCEL
                else POSTGRES_CONN_MAX_AGE
            ),

            conn_health_checks=True,

            # Recommandé avec les poolers
            # PostgreSQL utilisés en serverless.
            disable_server_side_cursors=(
                IS_VERCEL
            ),
        )
    )


    # On conserve l'instrumentation
    # django-prometheus.
    database_config[
        "ENGINE"
    ] = (
        "django_prometheus."
        "db.backends."
        "postgresql"
    )


    DATABASES = {
        "default": (
            database_config
        )
    }


else:

    POSTGRES_DB = (
        first_config(
            "POSTGRES_DB",
            "POSTGRES_DATABASE",
            "PGDATABASE",
            default="predictai",
        )
    )


    POSTGRES_USER = (
        first_config(
            "POSTGRES_USER",
            "PGUSER",
            default="predictai_user",
        )
    )


    POSTGRES_PASSWORD = (
        first_config(
            "POSTGRES_PASSWORD",
            "PGPASSWORD",
            default="",
        )
    )


    POSTGRES_HOST = (
        first_config(
            "POSTGRES_HOST",
            "PGHOST",
            default="127.0.0.1",
        )
    )


    POSTGRES_PORT = int(
        first_config(
            "POSTGRES_PORT",
            default="5432",
        )
    )


    DATABASES = {
        "default": {
            "ENGINE": (
                "django_prometheus."
                "db.backends."
                "postgresql"
            ),

            "NAME": (
                POSTGRES_DB
            ),

            "USER": (
                POSTGRES_USER
            ),

            "PASSWORD": (
                POSTGRES_PASSWORD
            ),

            "HOST": (
                POSTGRES_HOST
            ),

            "PORT": (
                POSTGRES_PORT
            ),

            "CONN_MAX_AGE": (
                POSTGRES_CONN_MAX_AGE
            ),

            "CONN_HEALTH_CHECKS": True,

            "OPTIONS": {
                "connect_timeout": config(
                    (
                        "POSTGRES_"
                        "CONNECT_TIMEOUT"
                    ),
                    default=5,
                    cast=int,
                ),
            },
        }
    }


# ============================================================
# PASSWORD VALIDATION
# ============================================================


AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth."
            "password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },

    {
        "NAME": (
            "django.contrib.auth."
            "password_validation."
            "MinimumLengthValidator"
        ),
    },

    {
        "NAME": (
            "django.contrib.auth."
            "password_validation."
            "CommonPasswordValidator"
        ),
    },

    {
        "NAME": (
            "django.contrib.auth."
            "password_validation."
            "NumericPasswordValidator"
        ),
    },
]


# ============================================================
# INTERNATIONALISATION
# ============================================================


LANGUAGE_CODE = (
    "fr-fr"
)


TIME_ZONE = (
    "UTC"
)


USE_I18N = True


USE_TZ = True


# ============================================================
# STATIC
# ============================================================


STATIC_URL = (
    "/static/"
)


STATICFILES_DIRS = [
    BASE_DIR
    / "static",
]


STATIC_ROOT = (
    BASE_DIR
    / "staticfiles"
)


# ============================================================
# STORAGE
# ============================================================


STORAGES = {
    "default": {
        "BACKEND": (
            "django.core.files.storage."
            "FileSystemStorage"
        ),
    },

    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage."
            "CompressedManifestStaticFilesStorage"
        ),
    },
}


# ============================================================
# MEDIA
# ============================================================
#
# Vercel :
# seul /tmp est inscriptible.
#
# Les fichiers ne sont PAS persistants entre
# les invocations.
# ============================================================


MEDIA_URL = (
    "/media/"
)


if IS_VERCEL:

    MEDIA_ROOT = (
        Path(
            tempfile.gettempdir()
        )
        / "predictai-media"
    )

else:

    MEDIA_ROOT = (
        BASE_DIR
        / "media"
    )


# ============================================================
# UPLOADS
# ============================================================
#
# Vercel Functions limite actuellement
# le payload HTTP à 4,5 MB.
# ============================================================


PREDICTAI_MAX_REQUEST_MB = config(
    "PREDICTAI_MAX_REQUEST_MB",
    default=(
        4
        if IS_VERCEL
        else 30
    ),
    cast=int,
)


PREDICTAI_MAX_REQUEST_BYTES = (
    PREDICTAI_MAX_REQUEST_MB
    * 1024
    * 1024
)


DATA_UPLOAD_MAX_MEMORY_SIZE = (
    5
    * 1024
    * 1024
)


FILE_UPLOAD_MAX_MEMORY_SIZE = (
    2
    * 1024
    * 1024
)


DATA_UPLOAD_MAX_NUMBER_FIELDS = (
    2000
)


# ============================================================
# DJANGO REST FRAMEWORK
# ============================================================


REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        (
            "rest_framework.authentication."
            "TokenAuthentication"
        ),
    ],

    "DEFAULT_PERMISSION_CLASSES": [
        (
            "rest_framework.permissions."
            "IsAuthenticated"
        ),
    ],

    "DEFAULT_RENDERER_CLASSES": [
        (
            "rest_framework.renderers."
            "JSONRenderer"
        ),
    ],

    "EXCEPTION_HANDLER": (
        "apps.core.api_exceptions."
        "predictai_exception_handler"
    ),

    "DEFAULT_SCHEMA_CLASS": (
        "drf_spectacular.openapi."
        "AutoSchema"
    ),
}


# ============================================================
# OPENAPI / SWAGGER / REDOC
# ============================================================


SPECTACULAR_SETTINGS = {
    "TITLE": (
        "PredictAI REST API"
    ),

    "DESCRIPTION": (
        "API REST v1 de PredictAI. "
        "Elle permet l'authentification "
        "par token, la prédiction du churn "
        "client, la consultation de "
        "l'historique, l'accès aux "
        "statistiques utilisateur et aux "
        "informations du modèle Machine "
        "Learning."
    ),

    "VERSION": (
        "1.0.0"
    ),

    "SERVE_INCLUDE_SCHEMA": False,

    "COMPONENT_SPLIT_REQUEST": True,

    "SCHEMA_PATH_PREFIX": (
        r"/api/v1"
    ),

    "SORT_OPERATIONS": True,

    "SERVE_PERMISSIONS": [
        (
            "rest_framework.permissions."
            "AllowAny"
        ),
    ],

    "SERVE_AUTHENTICATION": [],

    "SWAGGER_UI_SETTINGS": {
        "deepLinking": True,
        "persistAuthorization": True,
        "displayOperationId": False,
    },

    "REDOC_UI_SETTINGS": {
        "hideDownloadButton": False,
        "nativeScrollbars": True,
    },

    "TAGS": [
        {
            "name": (
                "Documentation"
            ),

            "description": (
                "Informations générales "
                "sur l'API PredictAI."
            ),
        },

        {
            "name": (
                "Authentification"
            ),

            "description": (
                "Création et révocation "
                "des tokens API."
            ),
        },

        {
            "name": (
                "Compte"
            ),

            "description": (
                "Informations relatives "
                "à l'utilisateur "
                "authentifié."
            ),
        },

        {
            "name": (
                "Prédictions"
            ),

            "description": (
                "Prédiction du churn et "
                "historique utilisateur."
            ),
        },

        {
            "name": (
                "Statistiques"
            ),

            "description": (
                "Statistiques consolidées "
                "des prédictions."
            ),
        },

        {
            "name": (
                "Modèle"
            ),

            "description": (
                "Informations publiques "
                "sur le modèle Machine "
                "Learning."
            ),
        },
    ],

    "CONTACT": {
        "name": (
            "PredictAI"
        ),
    },
}


# ============================================================
# DEFAULT PRIMARY KEY
# ============================================================


DEFAULT_AUTO_FIELD = (
    "django.db.models.BigAutoField"
)


# ============================================================
# REDIS
# ============================================================


REDIS_HOST = config(
    "REDIS_HOST",
    default="127.0.0.1",
)


REDIS_PORT = config(
    "REDIS_PORT",
    default=6379,
    cast=int,
)


REDIS_URL = (
    f"redis://"
    f"{REDIS_HOST}:"
    f"{REDIS_PORT}/0"
)


# ============================================================
# CACHE
# ============================================================


PREDICTAI_CACHE_BACKEND = (
    config(
        "PREDICTAI_CACHE_BACKEND",
        default="locmem",
    )
    .strip()
    .lower()
)


PREDICTAI_CACHE_URL = config(
    "PREDICTAI_CACHE_URL",
    default=(
        f"redis://"
        f"{REDIS_HOST}:"
        f"{REDIS_PORT}/1"
    ),
)


if (
    PREDICTAI_CACHE_BACKEND
    == "redis"
):

    CACHES = {
        "default": {
            "BACKEND": (
                "django_prometheus."
                "cache.backends.redis."
                "RedisCache"
            ),

            "LOCATION": (
                PREDICTAI_CACHE_URL
            ),

            "KEY_PREFIX": (
                "predictai"
            ),

            "TIMEOUT": 300,
        }
    }


else:

    CACHES = {
        "default": {
            "BACKEND": (
                "django_prometheus."
                "cache.backends.locmem."
                "LocMemCache"
            ),

            "LOCATION": (
                "predictai-default-cache"
            ),

            "KEY_PREFIX": (
                "predictai"
            ),

            "TIMEOUT": 300,
        }
    }


# ============================================================
# RATE LIMITING
# ============================================================


PREDICTAI_RATE_LIMIT_ENABLED = (
    config(
        (
            "PREDICTAI_RATE_LIMIT_"
            "ENABLED"
        ),
        default=IS_PRODUCTION,
        cast=bool,
    )
)


PREDICTAI_RATE_LIMITS = {
    "accounts:login": {
        "limit": 10,
        "window": 60,
    },

    "accounts:register": {
        "limit": 5,
        "window": 3600,
    },

    "predictions:predict": {
        "limit": 60,
        "window": 60,
    },

    "predictions:batch": {
        "limit": 12,
        "window": 300,
    },

    "mlops:retrain": {
        "limit": 5,
        "window": 3600,
    },
}


# ============================================================
# CONTENT SECURITY POLICY
# ============================================================


PREDICTAI_CSP_ENABLED = config(
    "PREDICTAI_CSP_ENABLED",
    default=True,
    cast=bool,
)


PREDICTAI_CSP_REPORT_ONLY = (
    config(
        (
            "PREDICTAI_CSP_"
            "REPORT_ONLY"
        ),
        default=True,
        cast=bool,
    )
)


PREDICTAI_CSP_POLICY = (
    "default-src 'self'; "
    "base-uri 'self'; "
    "object-src 'none'; "
    "frame-ancestors 'none'; "
    "form-action 'self'; "

    "script-src "
    "'self' "
    "'unsafe-inline' "
    "https://cdn.jsdelivr.net "
    "https://cdn.plot.ly; "

    "style-src "
    "'self' "
    "'unsafe-inline' "
    "https://cdn.jsdelivr.net; "

    "font-src "
    "'self' "
    "data: "
    "https://cdn.jsdelivr.net; "

    "img-src "
    "'self' "
    "data: "
    "blob:; "

    "connect-src "
    "'self'; "

    "worker-src "
    "'self' "
    "blob:;"
)


# ============================================================
# CELERY
# ============================================================
#
# Sur Vercel il n'y a pas de worker Celery
# permanent.
#
# Les tâches sont donc exécutées immédiatement
# dans la Function.
#
# Pour un vrai traitement asynchrone à grande
# échelle il faudra ensuite utiliser Vercel
# Queues ou un worker externe.
# ============================================================


if IS_VERCEL:

    CELERY_BROKER_URL = (
        "memory://"
    )

    CELERY_RESULT_BACKEND = (
        "cache+memory://"
    )

    CELERY_TASK_ALWAYS_EAGER = True

    CELERY_TASK_EAGER_PROPAGATES = True


else:

    CELERY_BROKER_URL = (
        REDIS_URL
    )

    CELERY_RESULT_BACKEND = (
        REDIS_URL
    )

    CELERY_TASK_ALWAYS_EAGER = False

    CELERY_TASK_EAGER_PROPAGATES = False


CELERY_TIMEZONE = (
    TIME_ZONE
)


CELERY_ENABLE_UTC = True


CELERY_ACCEPT_CONTENT = [
    "json",
]


CELERY_TASK_SERIALIZER = (
    "json"
)


CELERY_RESULT_SERIALIZER = (
    "json"
)


CELERY_TASK_TRACK_STARTED = True


CELERY_WORKER_SEND_TASK_EVENTS = True


CELERY_TASK_SEND_SENT_EVENT = True


# ============================================================
# CELERY BEAT
# ============================================================


CELERY_BEAT_SCHEDULE = {
    (
        "recover-stale-"
        "prediction-batches"
    ): {
        "task": (
            "predictions."
            "recover_stale_batches"
        ),

        "schedule": 300.0,

        "kwargs": {
            "stale_minutes": 10,
        },
    },

    (
        "cleanup-old-"
        "prediction-batch-files"
    ): {
        "task": (
            "predictions."
            "cleanup_old_batch_files"
        ),

        "schedule": crontab(
            hour=3,
            minute=0,
        ),

        "kwargs": {
            "retention_days": 7,
        },
    },
}


# ============================================================
# MACHINE LEARNING
# ============================================================


PREDICTAI_MODEL_PATH = (
    BASE_DIR
    / "artifacts"
    / "models"
    / "predictai_churn_v1.joblib"
)


PREDICTAI_MODEL_SOURCE = (
    config(
        "PREDICTAI_MODEL_SOURCE",
        default="local",
    )
    .strip()
    .lower()
)


# ============================================================
# MLFLOW
# ============================================================


MLFLOW_TRACKING_URI = config(
    "MLFLOW_TRACKING_URI",
    default=(
        "http://127.0.0.1:5050"
    ),
)


MLFLOW_EXPERIMENT_NAME = config(
    "MLFLOW_EXPERIMENT_NAME",
    default=(
        "PredictAI-Churn"
    ),
)


MLFLOW_REGISTERED_MODEL_NAME = (
    config(
        (
            "MLFLOW_REGISTERED_"
            "MODEL_NAME"
        ),
        default=(
            "PredictAI-Churn-Model"
        ),
    )
)


MLFLOW_REGISTERED_MODEL_ALIAS = (
    config(
        (
            "MLFLOW_REGISTERED_"
            "MODEL_ALIAS"
        ),
        default="champion",
    )
)


PREDICTAI_MLFLOW_MODEL_URI = (
    config(
        "PREDICTAI_MLFLOW_MODEL_URI",
        default=(
            f"models:/"
            f"{MLFLOW_REGISTERED_MODEL_NAME}"
            f"@{MLFLOW_REGISTERED_MODEL_ALIAS}"
        ),
    )
)


PREDICTAI_MLFLOW_FALLBACK_TO_LOCAL = (
    config(
        (
            "PREDICTAI_MLFLOW_"
            "FALLBACK_TO_LOCAL"
        ),
        default=True,
        cast=bool,
    )
)


# ============================================================
# MLOPS / RETRAINING
# ============================================================


PREDICTAI_RETRAIN_MAX_UPLOAD_MB = (
    config(
        (
            "PREDICTAI_RETRAIN_"
            "MAX_UPLOAD_MB"
        ),
        default=(
            4
            if IS_VERCEL
            else 25
        ),
        cast=int,
    )
)


PREDICTAI_RETRAIN_MIN_ROWS = (
    config(
        (
            "PREDICTAI_RETRAIN_"
            "MIN_ROWS"
        ),
        default=100,
        cast=int,
    )
)


# ============================================================
# AUTHENTIFICATION WEB
# ============================================================


LOGIN_URL = (
    "accounts:login"
)


LOGIN_REDIRECT_URL = (
    "dashboard:dashboard"
)


LOGOUT_REDIRECT_URL = (
    "accounts:login"
)


# ============================================================
# PROMETHEUS
# ============================================================


PROMETHEUS_METRIC_NAMESPACE = (
    "predictai"
)


PROMETHEUS_EXPORT_MIGRATIONS = False


PROMETHEUS_LATENCY_BUCKETS = (
    0.01,
    0.025,
    0.05,
    0.075,
    0.1,
    0.25,
    0.5,
    0.75,
    1.0,
    2.5,
    5.0,
    7.5,
    10.0,
    25.0,
    50.0,
    75.0,
    float(
        "inf"
    ),
)


# ============================================================
# LOGGING
# ============================================================


LOG_LEVEL = (
    config(
        "LOG_LEVEL",
        default="INFO",
    )
    .strip()
    .upper()
)


LOGGING = {
    "version": 1,

    "disable_existing_loggers": False,

    "formatters": {
        "verbose": {
            "format": (
                "{levelname} "
                "{asctime} "
                "{name} "
                "{message}"
            ),

            "style": "{",
        },
    },

    "handlers": {
        "console": {
            "class": (
                "logging.StreamHandler"
            ),

            "formatter": (
                "verbose"
            ),
        },
    },

    "root": {
        "handlers": [
            "console",
        ],

        "level": (
            LOG_LEVEL
        ),
    },

    "loggers": {
        "django.security": {
            "handlers": [
                "console",
            ],

            "level": (
                "WARNING"
            ),

            "propagate": False,
        },

        "apps": {
            "handlers": [
                "console",
            ],

            "level": (
                LOG_LEVEL
            ),

            "propagate": False,
        },

        "celery": {
            "handlers": [
                "console",
            ],

            "level": (
                LOG_LEVEL
            ),

            "propagate": False,
        },
    },
}