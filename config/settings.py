from pathlib import Path

from celery.schedules import crontab
from decouple import Csv, config


# ============================================================
# CHEMIN RACINE DU PROJET
# ============================================================


BASE_DIR = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)


# ============================================================
# SÉCURITÉ DE BASE
# ============================================================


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
    default=(
        "127.0.0.1,"
        "localhost"
    ),
    cast=Csv(),
)


# ============================================================
# ENVIRONNEMENT PREDICTAI
# ============================================================
#
# development
# production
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
# ENDPOINTS INTERNES EXEMPTÉS DE REDIRECTION HTTPS
# ============================================================
#
# Prometheus et les healthchecks communiquent
# directement sur le réseau Docker en HTTP.
#
# Ils ne doivent donc pas être redirigés vers
# HTTPS par SecurityMiddleware.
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
# CSRF - ORIGINES DE CONFIANCE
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
# PROXY DE CONFIANCE
# ============================================================
#
# À activer uniquement derrière un reverse proxy
# que nous contrôlons.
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
# APPLICATIONS DJANGO
# ============================================================


DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]


# ============================================================
# APPLICATIONS EXTERNES
# ============================================================


THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework.authtoken",

    # --------------------------------------------------------
    # PHASE 18
    # Monitoring Django / Prometheus
    # --------------------------------------------------------

    "django_prometheus",
]


# ============================================================
# APPLICATIONS PREDICTAI
# ============================================================


LOCAL_APPS = [
    "apps.core.apps.CoreConfig",
    "apps.accounts.apps.AccountsConfig",
    "apps.predictions.apps.PredictionsConfig",
    "apps.dashboard.apps.DashboardConfig",
    "apps.ml_engine.apps.MlEngineConfig",

    # --------------------------------------------------------
    # PHASE 13
    # Notifications + AuditLog
    # --------------------------------------------------------

    (
        "apps.notifications.apps."
        "NotificationsConfig"
    ),

    # --------------------------------------------------------
    # PHASE 14
    # MLOps
    # --------------------------------------------------------

    "apps.mlops.apps.MLOpsConfig",

    # --------------------------------------------------------
    # PHASE 18
    # Observabilité
    # --------------------------------------------------------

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
# MODÈLE UTILISATEUR
# ============================================================


AUTH_USER_MODEL = (
    "accounts.User"
)


# ============================================================
# MIDDLEWARES
# ============================================================
#
# Important :
#
# PrometheusBeforeMiddleware
#     doit être placé avant les autres.
#
# PrometheusAfterMiddleware
#     doit être placé après les autres.
# ============================================================


MIDDLEWARE = [
    # --------------------------------------------------------
    # PROMETHEUS - AVANT
    # --------------------------------------------------------

    (
        "django_prometheus.middleware."
        "PrometheusBeforeMiddleware"
    ),

    # --------------------------------------------------------
    # SÉCURITÉ DJANGO
    # --------------------------------------------------------

    (
        "django.middleware.security."
        "SecurityMiddleware"
    ),

    # --------------------------------------------------------
    # WHITENOISE
    # PHASE 17
    # --------------------------------------------------------

    (
        "whitenoise.middleware."
        "WhiteNoiseMiddleware"
    ),

    # --------------------------------------------------------
    # COMPRESSION HTTP
    # --------------------------------------------------------

    (
        "django.middleware.gzip."
        "GZipMiddleware"
    ),

    # --------------------------------------------------------
    # HEADERS SÉCURITÉ PREDICTAI
    # --------------------------------------------------------

    (
        "apps.core.security_middleware."
        "PredictAISecurityHeadersMiddleware"
    ),

    # --------------------------------------------------------
    # SESSIONS
    # --------------------------------------------------------

    (
        "django.contrib.sessions.middleware."
        "SessionMiddleware"
    ),

    # --------------------------------------------------------
    # HTTP COMMUN
    # --------------------------------------------------------

    (
        "django.middleware.common."
        "CommonMiddleware"
    ),

    # --------------------------------------------------------
    # CONDITIONAL GET / ETAG
    # --------------------------------------------------------

    (
        "django.middleware.http."
        "ConditionalGetMiddleware"
    ),

    # --------------------------------------------------------
    # LIMITE DE TAILLE DES REQUÊTES
    # --------------------------------------------------------

    (
        "apps.core.security_middleware."
        "RequestSizeLimitMiddleware"
    ),

    # --------------------------------------------------------
    # CSRF
    # --------------------------------------------------------

    (
        "django.middleware.csrf."
        "CsrfViewMiddleware"
    ),

    # --------------------------------------------------------
    # AUTHENTIFICATION
    # --------------------------------------------------------

    (
        "django.contrib.auth.middleware."
        "AuthenticationMiddleware"
    ),

    # --------------------------------------------------------
    # RATE LIMITING
    # --------------------------------------------------------

    (
        "apps.core.security_middleware."
        "PredictAIRateLimitMiddleware"
    ),

    # --------------------------------------------------------
    # PROTECTION CACHE PAGES PRIVÉES
    # --------------------------------------------------------

    (
        "apps.core.middleware."
        "PrivateNoCacheMiddleware"
    ),

    # --------------------------------------------------------
    # MESSAGES DJANGO
    # --------------------------------------------------------

    (
        "django.contrib.messages.middleware."
        "MessageMiddleware"
    ),

    # --------------------------------------------------------
    # CLICKJACKING
    # --------------------------------------------------------

    (
        "django.middleware.clickjacking."
        "XFrameOptionsMiddleware"
    ),

    # --------------------------------------------------------
    # PROMETHEUS - APRÈS
    # --------------------------------------------------------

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
# SERVEUR WSGI
# ============================================================


WSGI_APPLICATION = (
    "config.wsgi.application"
)


# ============================================================
# BASE DE DONNÉES
# POSTGRESQL + PROMETHEUS
# ============================================================
#
# Le backend django-prometheus enveloppe
# le backend PostgreSQL Django pour mesurer :
#
# - requêtes ;
# - erreurs ;
# - durées ;
# - connexions.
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

        # ----------------------------------------------------
        # CONNEXIONS PERSISTANTES
        # ----------------------------------------------------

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
# VALIDATION DES MOTS DE PASSE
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
# FICHIERS STATIQUES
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
# WHITENOISE / STORAGE
# PHASE 17
# ============================================================


STORAGES = {
    # --------------------------------------------------------
    # MÉDIAS
    # --------------------------------------------------------

    "default": {
        "BACKEND": (
            "django.core.files.storage."
            "FileSystemStorage"
        ),
    },

    # --------------------------------------------------------
    # STATIC
    # --------------------------------------------------------

    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage."
            "CompressedManifestStaticFilesStorage"
        ),
    },
}


# ============================================================
# FICHIERS UTILISATEURS
# ============================================================


MEDIA_URL = (
    "media/"
)


MEDIA_ROOT = (
    BASE_DIR
    / "media"
)


# ============================================================
# PROTECTION DES UPLOADS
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
    # EXCEPTIONS
    # --------------------------------------------------------

    "EXCEPTION_HANDLER": (
        "apps.core.api_exceptions."
        "predictai_exception_handler"
    ),
}


# ============================================================
# CLÉ PRIMAIRE PAR DÉFAUT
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


# ------------------------------------------------------------
# Redis DB 0 :
#
# - Celery broker ;
# - Celery results.
# ------------------------------------------------------------


REDIS_URL = (
    f"redis://"
    f"{REDIS_HOST}:"
    f"{REDIS_PORT}/0"
)


# ============================================================
# CACHE DJANGO + PROMETHEUS
# ============================================================
#
# Développement :
#
# PREDICTAI_CACHE_BACKEND=locmem
#
# Docker / production :
#
# PREDICTAI_CACHE_BACKEND=redis
#
# Redis DB 1 est volontairement séparée
# de Celery DB 0.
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
    # --------------------------------------------------------
    # LOGIN
    # 10 tentatives / minute
    # --------------------------------------------------------

    "accounts:login": {
        "limit": 10,
        "window": 60,
    },

    # --------------------------------------------------------
    # INSCRIPTION
    # 5 / heure
    # --------------------------------------------------------

    "accounts:register": {
        "limit": 5,
        "window": 3600,
    },

    # --------------------------------------------------------
    # PRÉDICTION
    # 60 / minute
    # --------------------------------------------------------

    "predictions:predict": {
        "limit": 60,
        "window": 60,
    },

    # --------------------------------------------------------
    # BATCH
    # 12 / 5 minutes
    # --------------------------------------------------------

    "predictions:batch": {
        "limit": 12,
        "window": 300,
    },

    # --------------------------------------------------------
    # RETRAINING
    # 5 / heure
    # --------------------------------------------------------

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
# CELERY EVENTS
# PHASE 18
# ============================================================
#
# Requis par celery-exporter pour observer :
#
# - workers ;
# - tasks sent ;
# - tasks received ;
# - success ;
# - failure ;
# - runtime.
# ============================================================


CELERY_WORKER_SEND_TASK_EVENTS = True


CELERY_TASK_SEND_SENT_EVENT = True


# ============================================================
# CELERY BEAT
# ============================================================


CELERY_BEAT_SCHEDULE = {
    # --------------------------------------------------------
    # RÉCUPÉRATION DES BATCHS BLOQUÉS
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # NETTOYAGE DES ANCIENS CSV
    # --------------------------------------------------------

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
# PREDICTAI - MACHINE LEARNING
# ============================================================


# ------------------------------------------------------------
# MODÈLE LOCAL
# ------------------------------------------------------------


PREDICTAI_MODEL_PATH = (
    BASE_DIR
    / "artifacts"
    / "models"
    / "predictai_churn_v1.joblib"
)


# ============================================================
# SOURCE ACTIVE DU MODÈLE
# ============================================================
#
# local
# mlflow
# ============================================================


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
# AUTHENTIFICATION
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
# PROMETHEUS / DJANGO-PROMETHEUS
# PHASE 18
# ============================================================
#
# Ce namespace transforme par exemple :
#
# django_http_requests_total...
#
# en :
#
# predictai_django_http_requests_total...
# ============================================================


PROMETHEUS_METRIC_NAMESPACE = (
    "predictai"
)


# ------------------------------------------------------------
# MÉTRIQUES DES MIGRATIONS
# ------------------------------------------------------------


PROMETHEUS_EXPORT_MIGRATIONS = False


# ------------------------------------------------------------
# HISTOGRAMMES DE LATENCE HTTP
# ------------------------------------------------------------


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
#
# Les logs console sont récupérés en Docker
# par Grafana Alloy puis envoyés vers Loki.
#
# On privilégie donc stdout/stderr plutôt
# qu'un fichier local.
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

    # --------------------------------------------------------
    # FORMATTERS
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # HANDLERS
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # LOGGER RACINE
    # --------------------------------------------------------

    "root": {
        "handlers": [
            "console",
        ],

        "level": (
            LOG_LEVEL
        ),
    },

    # --------------------------------------------------------
    # LOGGERS SPÉCIFIQUES
    # --------------------------------------------------------

    "loggers": {
        # ----------------------------------------------------
        # SÉCURITÉ DJANGO
        # ----------------------------------------------------

        "django.security": {
            "handlers": [
                "console",
            ],

            "level": (
                "WARNING"
            ),

            "propagate": False,
        },

        # ----------------------------------------------------
        # APPLICATIONS PREDICTAI
        # ----------------------------------------------------

        "apps": {
            "handlers": [
                "console",
            ],

            "level": (
                LOG_LEVEL
            ),

            "propagate": False,
        },

        # ----------------------------------------------------
        # CELERY
        # ----------------------------------------------------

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