from django.conf import settings
from django.http import Http404
from django.urls import path


app_name = "monitoring"


METRICS_ENABLED = getattr(
    settings,
    "PREDICTAI_ENABLE_METRICS",
    True,
)


if METRICS_ENABLED:

    from .views import (
        metrics_view,
    )


else:

    def metrics_view(
        request,
    ):
        """
        Les métriques Prometheus ne doivent
        pas être publiquement exposées dans
        le déploiement Vercel.
        """

        raise Http404


urlpatterns = [
    path(
        "metrics/",
        metrics_view,
        name="metrics",
    ),
]