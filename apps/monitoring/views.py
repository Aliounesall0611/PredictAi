from __future__ import annotations

import os

from django.http import (
    HttpResponse,
)
from django.views.decorators.http import (
    require_GET,
)

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    REGISTRY,
    CollectorRegistry,
    generate_latest,
    multiprocess,
)

from .collectors import (
    PredictAIBusinessCollector,
)


# ============================================================
# MÉTRIQUES DJANGO / PROMETHEUS
# ============================================================


def _get_system_metrics() -> bytes:
    """
    Retourne les métriques techniques.

    Cas 1 :
    runserver / tests
        -> REGISTRY global prometheus_client.

    Cas 2 :
    Gunicorn multiprocess
        -> fusion des métriques des workers.
    """

    multiprocess_directory = (
        os.environ.get(
            "PROMETHEUS_MULTIPROC_DIR"
        )
        or os.environ.get(
            "prometheus_multiproc_dir"
        )
    )

    if not multiprocess_directory:
        return generate_latest(
            REGISTRY
        )

    registry = (
        CollectorRegistry()
    )

    multiprocess.MultiProcessCollector(
        registry
    )

    return generate_latest(
        registry
    )


# ============================================================
# MÉTRIQUES MÉTIER PREDICTAI
# ============================================================


def _get_business_metrics() -> bytes:
    """
    Construit un registre temporaire.

    Le collecteur métier n'est donc jamais
    enregistré pendant AppConfig.ready().

    Les requêtes PostgreSQL sont exécutées
    uniquement lorsqu'un scrape /metrics/
    est réellement effectué.
    """

    registry = (
        CollectorRegistry(
            auto_describe=False
        )
    )

    registry.register(
        PredictAIBusinessCollector()
    )

    return generate_latest(
        registry
    )


# ============================================================
# ENDPOINT /metrics/
# ============================================================


@require_GET
def metrics_view(
    request,
):
    """
    Endpoint Prometheus de PredictAI.

    Il combine :

    - métriques Django ;
    - métriques Python ;
    - métriques Prometheus ;
    - métriques métier PredictAI.

    Cet endpoint doit rester interne en
    environnement de production.
    """

    system_metrics = (
        _get_system_metrics()
    )

    business_metrics = (
        _get_business_metrics()
    )

    payload = (
        system_metrics
        + b"\n"
        + business_metrics
    )

    response = HttpResponse(
        payload,
        content_type=(
            CONTENT_TYPE_LATEST
        ),
    )

    response[
        "Cache-Control"
    ] = (
        "no-store, "
        "no-cache, "
        "must-revalidate"
    )

    return response