from __future__ import annotations

from django.shortcuts import render

from .history_exports import (
    build_history_analytics_csv_response,
    build_history_csv_response,
)
from .history_services import (
    build_history_context,
)


# ============================================================
# HISTORIQUE AVANCÉ
# ============================================================


def history_page_response(
    request,
):
    """
    Gère toute la Phase 12 :

    - historique ;
    - recherche ;
    - filtres ;
    - tri ;
    - pagination ;
    - export détaillé ;
    - export analytique.

    L'authentification reste appliquée dans
    apps.predictions.views.history_view.
    """

    export_type = (
        str(
            request.GET.get(
                "export",
                "",
            )
            or ""
        )
        .strip()
        .lower()
    )

    # --------------------------------------------------------
    # EXPORT CSV DÉTAILLÉ
    # --------------------------------------------------------

    if export_type == "csv":
        return (
            build_history_csv_response(
                user=request.user,
                query_params=(
                    request.GET
                ),
            )
        )

    # --------------------------------------------------------
    # EXPORT ANALYTIQUE
    # --------------------------------------------------------

    if (
        export_type
        == "analytics"
    ):
        return (
            build_history_analytics_csv_response(
                user=request.user,
                query_params=(
                    request.GET
                ),
            )
        )

    # --------------------------------------------------------
    # PAGE HTML
    # --------------------------------------------------------

    context = (
        build_history_context(
            user=request.user,
            query_params=(
                request.GET
            ),
        )
    )

    return render(
        request,
        "predictions/history.html",
        context,
    )