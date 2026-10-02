"""
URL configuration for PredictAI.
"""

from django.contrib import admin
from django.urls import (
    include,
    path,
)

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from apps.accounts.api_views import (
    CurrentUserAPIView,
)

from apps.core.api_views import (
    APIDocumentationAPIView,
    APIRootAPIView,
)

from apps.core.health_views import (
    health_live_view,
    health_ready_view,
)


urlpatterns = [
    # ======================================================
    # HEALTH CHECKS
    # ======================================================

    path(
        "health/live/",
        health_live_view,
        name="health_live",
    ),

    path(
        "health/ready/",
        health_ready_view,
        name="health_ready",
    ),


    # ======================================================
    # ADMINISTRATION
    # ======================================================

    path(
        "admin/",
        admin.site.urls,
    ),


    # ======================================================
    # API REST V1 - RACINE
    # ======================================================

    path(
        "api/v1/",
        APIRootAPIView.as_view(),
        name="api_root",
    ),


    # ======================================================
    # DOCUMENTATION JSON HISTORIQUE
    # ======================================================
    #
    # Conservée pour compatibilité avec les tests
    # et les consommateurs actuels.
    # ======================================================

    path(
        "api/v1/docs/",
        APIDocumentationAPIView.as_view(),
        name="api_docs",
    ),


    # ======================================================
    # PHASE 20
    # OPENAPI
    # ======================================================

    path(
        "api/v1/schema/",
        SpectacularAPIView.as_view(),
        name="api_schema",
    ),


    # ======================================================
    # PHASE 20
    # SWAGGER UI
    # ======================================================

    path(
        "api/v1/swagger/",
        SpectacularSwaggerView.as_view(
            url_name="api_schema"
        ),
        name="api_swagger",
    ),


    # ======================================================
    # PHASE 20
    # REDOC
    # ======================================================

    path(
        "api/v1/redoc/",
        SpectacularRedocView.as_view(
            url_name="api_schema"
        ),
        name="api_redoc",
    ),


    # ======================================================
    # AUTHENTIFICATION API
    # ======================================================

    path(
        "api/v1/auth/",
        include(
            "apps.accounts.api_urls"
        ),
    ),


    # ======================================================
    # UTILISATEUR COURANT
    # ======================================================

    path(
        "api/v1/me/",
        CurrentUserAPIView.as_view(),
        name="api_current_user",
    ),


    # ======================================================
    # API PRÉDICTIONS
    # ======================================================

    path(
        "api/v1/",
        include(
            "apps.predictions.api_urls"
        ),
    ),


    # ======================================================
    # INTERFACE WEB - ACCOUNTS
    # ======================================================

    path(
        "",
        include(
            "apps.accounts.urls"
        ),
    ),


    # ======================================================
    # INTERFACE WEB - CORE
    # ======================================================

    path(
        "",
        include(
            "apps.core.urls"
        ),
    ),


    # ======================================================
    # DASHBOARD
    # ======================================================

    path(
        "",
        include(
            "apps.dashboard.urls"
        ),
    ),


    # ======================================================
    # PRÉDICTIONS
    # ======================================================

    path(
        "",
        include(
            "apps.predictions.urls"
        ),
    ),


    # ======================================================
    # NOTIFICATIONS / AUDIT
    # ======================================================

    path(
        "",
        include(
            "apps.notifications.urls"
        ),
    ),


    # ======================================================
    # MLOPS
    # ======================================================

    path(
        "",
        include(
            "apps.mlops.urls"
        ),
    ),


    # ======================================================
    # MONITORING
    # ======================================================

    path(
        "",
        include(
            "apps.monitoring.urls"
        ),
    ),
]