from django.conf import settings
from django.http import HttpResponse
from django.urls import path

from .permissions import (
    staff_required,
)


app_name = "mlops"


MLOPS_ENABLED = getattr(
    settings,
    "PREDICTAI_ENABLE_MLOPS",
    True,
)


# ============================================================
# MODE NORMAL
# ============================================================


if MLOPS_ENABLED:

    from .views import (
        job_detail_view,
        mlops_dashboard_view,
        promote_version_view,
        start_retraining_view,
    )


# ============================================================
# MODE VERCEL
# ============================================================


else:

    @staff_required
    def mlops_unavailable_view(
        request,
        *args,
        **kwargs,
    ):
        response = HttpResponse(
            (
                "Le module MLOps avancé "
                "n'est pas disponible sur "
                "le déploiement Vercel. "
                "Les prédictions PredictAI "
                "restent disponibles."
            ),
            status=503,
            content_type=(
                "text/plain; charset=utf-8"
            ),
        )

        response[
            "Cache-Control"
        ] = "no-store"

        return response


    mlops_dashboard_view = (
        mlops_unavailable_view
    )

    start_retraining_view = (
        mlops_unavailable_view
    )

    job_detail_view = (
        mlops_unavailable_view
    )

    promote_version_view = (
        mlops_unavailable_view
    )


# ============================================================
# URLS
# ============================================================


urlpatterns = [
    path(
        "mlops/",
        mlops_dashboard_view,
        name="dashboard",
    ),

    path(
        "mlops/retrain/",
        start_retraining_view,
        name="retrain",
    ),

    path(
        (
            "mlops/jobs/"
            "<int:pk>/"
        ),
        job_detail_view,
        name="job_detail",
    ),

    path(
        "mlops/promote/",
        promote_version_view,
        name="promote",
    ),
]