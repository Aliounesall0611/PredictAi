"""
URL configuration for PredictAI.
"""

from django.contrib import admin
from django.urls import (
    include,
    path,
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

    path(
        "api/v1/docs/",
        APIDocumentationAPIView.as_view(),
        name="api_docs",
    ),


    # ======================================================
    # API REST V1 - AUTHENTIFICATION
    # ======================================================

    path(
        "api/v1/auth/",
        include(
            "apps.accounts.api_urls"
        ),
    ),


    # ======================================================
    # API REST V1 - UTILISATEUR
    # ======================================================

    path(
        "api/v1/me/",
        CurrentUserAPIView.as_view(),
        name="api_current_user",
    ),


    # ======================================================
    # API REST V1 - PREDICTAI
    # ======================================================

    path(
        "api/v1/",
        include(
            "apps.predictions.api_urls"
        ),
    ),
    


    # ======================================================
    # INTERFACE WEB - COMPTES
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
    # INTERFACE WEB - DASHBOARD
    # ======================================================

    path(
        "",
        include(
            "apps.dashboard.urls"
        ),
    ),


    # ======================================================
    # INTERFACE WEB - PRÉDICTIONS
    # ======================================================

    path(
        "",
        include(
            "apps.predictions.urls"
        ),
    ),


    # ======================================================
    # INTERFACE WEB - NOTIFICATIONS / AUDIT
    # PHASE 13
    # ======================================================

    path(
        "",
        include(
            "apps.notifications.urls"
        ),
    ),
    
    # ======================================================
    # INTERFACE WEB - MLOPS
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