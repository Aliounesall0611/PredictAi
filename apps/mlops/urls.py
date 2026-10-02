from django.urls import path

from .views import (
    job_detail_view,
    mlops_dashboard_view,
    promote_version_view,
    start_retraining_view,
)


app_name = "mlops"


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