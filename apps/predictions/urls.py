from django.urls import path

from . import views
from .batch_views import (
    batch_detail_view,
    batch_download_view,
    batch_history_view,
    batch_status_view,
    batch_template_download_view,
    batch_upload_view,
)


app_name = "predictions"


urlpatterns = [
    # ======================================================
    # PRÉDICTION INDIVIDUELLE
    # ======================================================

    path(
        "predict/",
        views.predict_view,
        name="predict",
    ),

    # ======================================================
    # HISTORIQUE DES PRÉDICTIONS
    # ======================================================

    path(
        "history/",
        views.history_view,
        name="history",
    ),

    path(
        "history/<int:pk>/",
        views.prediction_detail_view,
        name="detail",
    ),

    # ======================================================
    # BATCH
    # ======================================================

    path(
        "batch/",
        batch_upload_view,
        name="batch",
    ),

    path(
        "batch/history/",
        batch_history_view,
        name="batch_history",
    ),

    path(
        "batch/template/download/",
        batch_template_download_view,
        name="batch_template",
    ),

    # ======================================================
    # STATUT TEMPS RÉEL
    # ======================================================

    path(
        "batch/<int:pk>/status/",
        batch_status_view,
        name="batch_status",
    ),

    # ======================================================
    # DÉTAIL
    # ======================================================

    path(
        "batch/<int:pk>/",
        batch_detail_view,
        name="batch_detail",
    ),

    # ======================================================
    # TÉLÉCHARGEMENT
    # ======================================================

    path(
        "batch/<int:pk>/download/",
        batch_download_view,
        name="batch_download",
    ),
]