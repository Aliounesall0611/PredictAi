from __future__ import annotations

import logging
from uuid import uuid4

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import (
    require_GET,
)


logger = logging.getLogger(
    __name__
)


# ============================================================
# OUTILS
# ============================================================


def _no_store(
    response,
):
    response[
        "Cache-Control"
    ] = (
        "no-store, "
        "no-cache, "
        "must-revalidate"
    )

    return response


# ============================================================
# LIVENESS
# ============================================================


@require_GET
def health_live_view(
    request,
):
    """
    Vérifie uniquement que Django répond.

    Ne dépend volontairement ni de PostgreSQL,
    ni de Redis, ni de MLflow.
    """

    response = JsonResponse(
        {
            "status": "ok",
            "service": "PredictAI",
        }
    )

    return _no_store(
        response
    )


# ============================================================
# READINESS
# ============================================================


@require_GET
def health_ready_view(
    request,
):
    """
    Vérifie les dépendances nécessaires au
    fonctionnement standard de Django.

    MLflow n'est pas testé ici :
    PredictAI peut fonctionner en mode local
    et possède déjà son mécanisme de fallback.
    """

    database_ok = False
    cache_ok = False

    # --------------------------------------------------------
    # POSTGRESQL
    # --------------------------------------------------------

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT 1"
            )

            value = (
                cursor.fetchone()
            )

            database_ok = (
                bool(
                    value
                )
                and value[
                    0
                ]
                == 1
            )

    except Exception:
        logger.exception(
            (
                "Readiness check : "
                "PostgreSQL indisponible."
            )
        )

    # --------------------------------------------------------
    # CACHE
    # --------------------------------------------------------

    cache_key = (
        "predictai:"
        "health:"
        f"{uuid4().hex}"
    )

    try:
        cache.set(
            cache_key,
            "ok",
            timeout=10,
        )

        cache_ok = (
            cache.get(
                cache_key
            )
            == "ok"
        )

        cache.delete(
            cache_key
        )

    except Exception:
        logger.exception(
            (
                "Readiness check : "
                "cache indisponible."
            )
        )

    ready = (
        database_ok
        and cache_ok
    )

    status_code = (
        200
        if ready
        else 503
    )

    response = JsonResponse(
        {
            "status": (
                "ready"
                if ready
                else "not_ready"
            ),
            "checks": {
                "database": (
                    database_ok
                ),
                "cache": (
                    cache_ok
                ),
            },
        },
        status=status_code,
    )

    return _no_store(
        response
    )