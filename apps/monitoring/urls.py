from django.urls import path

from .views import (
    metrics_view,
)


app_name = "monitoring"


urlpatterns = [
    path(
        "metrics/",
        metrics_view,
        name="metrics",
    ),
]