"""
Configuration URL principale de PredictAI.
"""

from django.contrib import admin
from django.urls import include, path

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
    # ========================================================
    # HEALTH
    # ========================================================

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


    # ========================================================
    # ADMIN
    # ========================================================

    path(
        "admin/",
        admin.site.urls,
    ),


    # ========================================================
    # API ROOT
    # ========================================================

    path(
        "api/v1/",
        APIRootAPIView.as_view(),
        name="api_root",
    ),


    # ========================================================
    # DOCUMENTATION JSON HISTORIQUE
    # ========================================================

    path(
        "api/v1/docs/",
        APIDocumentationAPIView.as_view(),
        name="api_docs",
    ),


    # ========================================================
    # OPENAPI
    # ========================================================

    path(
        "api/v1/schema/",
        SpectacularAPIView.as_view(),
        name="api_schema",
    ),


    # ========================================================
    # SWAGGER
    # ========================================================

    path(
        "api/v1/swagger/",
        SpectacularSwaggerView.as_view(
            url_name="api_schema",
        ),
        name="api_swagger",
    ),


    # ========================================================
    # REDOC
    # ========================================================

    path(
        "api/v1/redoc/",
        SpectacularRedocView.as_view(
            url_name="api_schema",
        ),
        name="api_redoc",
    ),


    # ========================================================
    # API AUTH
    # ========================================================

    path(
        "api/v1/auth/",
        include(
            "apps.accounts.api_urls"
        ),
    ),


    # ========================================================
    # CURRENT USER
    # ========================================================

    path(
        "api/v1/me/",
        CurrentUserAPIView.as_view(),
        name="api_current_user",
    ),


    # ========================================================
    # API PREDICTIONS
    # ========================================================

    path(
        "api/v1/",
        include(
            "apps.predictions.api_urls"
        ),
    ),


    # ========================================================
    # WEB APPLICATIONS
    # ========================================================

    path(
        "",
        include(
            "apps.accounts.urls"
        ),
    ),

    path(
        "",
        include(
            "apps.core.urls"
        ),
    ),

    path(
        "",
        include(
            "apps.dashboard.urls"
        ),
    ),

    path(
        "",
        include(
            "apps.predictions.urls"
        ),
    ),

    path(
        "",
        include(
            "apps.notifications.urls"
        ),
    ),

    path(
        "",
        include(
            "apps.mlops.urls"
        ),
    ),

    path(
        "",
        include(
            "apps.monitoring.urls"
        ),
    ),
]