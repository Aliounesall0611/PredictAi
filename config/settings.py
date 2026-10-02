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


SECRET_KEY = config(
    "SECRET_KEY"
)


DEBUG = config(
    "DEBUG",
    default=False,
    cast=bool,
)


ALLOWED_HOSTS = config(
    "ALLOWED_HOSTS",
    default="127.0.0.1,localhost",
    cast=Csv(),
)


# ============================================================
# ENVIRONNEMENT
# ============================================================


PREDICTAI_ENV = (
    config(
        "PREDICTAI_ENV",
        default="development",
    )
    .strip()
    .lower()
)


IS_PRODUCTION = (
    PREDICTAI_ENV
    == "production"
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
        default=IS_PRODUCTION,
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


# ============================================================
# REVERSE PROXY
# ============================================================


PREDICTAI_TRUST_PROXY_HEADERS = (
    config(
        (
            "PREDICTAI_TRUST_"
            "PROXY_HEADERS"
        ),
        default=False,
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
    # Django REST Framework
    "rest_framework",
    "rest_framework.authtoken",

    # Monitoring
    "django_prometheus",

    # Phase 20
    # OpenAPI / Swagger / ReDoc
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
# UTILISATEUR
# ============================================================


AUTH_USER_MODEL = (
    "accounts.User"
)


# ============================================================
# MIDDLEWARES
# ============================================================


MIDDLEWARE = [
    # Prometheus doit être premier.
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

    # Prometheus doit être dernier.
    (
        "django_prometheus.middleware."
        "PrometheusAfterMiddleware"
    ),
]


# ============================================================
# URLS
# ============================================================


ROOT_URLCONF = (
    "config.urls"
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
# WSGI
# ============================================================


WSGI_APPLICATION = (
    "config.wsgi.application"
)


# ============================================================
# POSTGRESQL + PROMETHEUS
# ============================================================


DATABASES = {
    "default": {
        "ENGINE": (
            "django_prometheus."
            "db.backends."
            "postgresql"
        ),

        "NAME": config(
            "POSTGRES_DB",
            default="predictai",
        ),

        "USER": config(
            "POSTGRES_USER",
            default="predictai_user",
        ),

        "PASSWORD": config(
            "POSTGRES_PASSWORD",
        ),

        "HOST": config(
            "POSTGRES_HOST",
            default="127.0.0.1",
        ),

        "PORT": config(
            "POSTGRES_PORT",
            default=5432,
            cast=int,
        ),

        "CONN_MAX_AGE": config(
            "POSTGRES_CONN_MAX_AGE",
            default=(
                60
                if IS_PRODUCTION
                else 0
            ),
            cast=int,
        ),

        "CONN_HEALTH_CHECKS": True,
    }
}


# ============================================================
# MOTS DE PASSE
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
    "static/"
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
# STORAGE / WHITENOISE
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


MEDIA_URL = (
    "media/"
)


MEDIA_ROOT = (
    BASE_DIR
    / "media"
)


# ============================================================
# UPLOADS / REQUEST SIZE
# ============================================================


PREDICTAI_MAX_REQUEST_MB = config(
    "PREDICTAI_MAX_REQUEST_MB",
    default=30,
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
    # --------------------------------------------------------
    # AUTHENTIFICATION
    # --------------------------------------------------------

    "DEFAULT_AUTHENTICATION_CLASSES": [
        (
            "rest_framework.authentication."
            "TokenAuthentication"
        ),
    ],

    # --------------------------------------------------------
    # PERMISSIONS
    # --------------------------------------------------------

    "DEFAULT_PERMISSION_CLASSES": [
        (
            "rest_framework.permissions."
            "IsAuthenticated"
        ),
    ],

    # --------------------------------------------------------
    # RENDERER
    # --------------------------------------------------------

    "DEFAULT_RENDERER_CLASSES": [
        (
            "rest_framework.renderers."
            "JSONRenderer"
        ),
    ],

    # --------------------------------------------------------
    # EXCEPTIONS PREDICTAI
    # --------------------------------------------------------

    "EXCEPTION_HANDLER": (
        "apps.core.api_exceptions."
        "predictai_exception_handler"
    ),

    # --------------------------------------------------------
    # PHASE 20
    # OPENAPI
    # --------------------------------------------------------

    "DEFAULT_SCHEMA_CLASS": (
        "drf_spectacular.openapi."
        "AutoSchema"
    ),
}


# ============================================================
# PHASE 20
# OPENAPI / SWAGGER / REDOC
# ============================================================


SPECTACULAR_SETTINGS = {
    "TITLE": (
        "PredictAI REST API"
    ),

    "DESCRIPTION": (
        "API REST de PredictAI pour "
        "l'authentification, la prédiction "
        "du churn client, la consultation "
        "de l'historique, les statistiques "
        "et les informations du modèle."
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
        "PREDICTAI_CSP_REPORT_ONLY",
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


CELERY_BROKER_URL = (
    REDIS_URL
)


CELERY_RESULT_BACKEND = (
    REDIS_URL
)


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


# ============================================================
# CELERY EVENTS / MONITORING
# ============================================================


CELERY_WORKER_SEND_TASK_EVENTS = True


CELERY_TASK_SEND_SENT_EVENT = True


# ============================================================
# CELERY BEAT
# ============================================================


CELERY_BEAT_SCHEDULE = {
    "recover-stale-prediction-batches": {
        "task": (
            "predictions."
            "recover_stale_batches"
        ),

        "schedule": 300.0,

        "kwargs": {
            "stale_minutes": 10,
        },
    },

    "cleanup-old-prediction-batch-files": {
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
        default=(
            "champion"
        ),
    )
)


PREDICTAI_MLFLOW_MODEL_URI = config(
    "PREDICTAI_MLFLOW_MODEL_URI",
    default=(
        f"models:/"
        f"{MLFLOW_REGISTERED_MODEL_NAME}"
        f"@{MLFLOW_REGISTERED_MODEL_ALIAS}"
    ),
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
        default=25,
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