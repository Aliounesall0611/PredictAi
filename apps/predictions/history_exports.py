from __future__ import annotations

import csv
from typing import Any

from django.db.models import (
    Avg,
    Count,
    Q,
)
from django.http import HttpResponse
from django.utils import timezone

from .history_services import (
    get_filtered_history_queryset,
    get_history_statistics,
)
from .models import Prediction


# ============================================================
# PROTECTION CSV INJECTION
# ============================================================


CSV_DANGEROUS_PREFIXES = (
    "=",
    "+",
    "-",
    "@",
    "\t",
    "\r",
)


def safe_csv_cell(
    value: Any,
) -> str:
    """
    Empêche une valeur texte contrôlée par
    l'utilisateur d'être interprétée comme
    formule par Excel / LibreOffice.
    """

    if value is None:
        return ""

    text = str(
        value
    )

    if text.startswith(
        CSV_DANGEROUS_PREFIXES
    ):
        return (
            "'"
            + text
        )

    return text


# ============================================================
# RÉPONSE CSV
# ============================================================


def _build_csv_response(
    *,
    filename_prefix: str,
) -> HttpResponse:
    now = timezone.localtime(
        timezone.now()
    )

    filename = (
        f"{filename_prefix}-"
        f"{now:%Y%m%d-%H%M%S}.csv"
    )

    response = HttpResponse(
        content_type=(
            "text/csv; charset=utf-8"
        )
    )

    response[
        "Content-Disposition"
    ] = (
        'attachment; '
        f'filename="{filename}"'
    )

    response[
        "Cache-Control"
    ] = "no-store"

    # BOM UTF-8 pour Excel.
    response.write(
        "\ufeff"
    )

    return response


def _get_writer(
    response: HttpResponse,
):
    return csv.writer(
        response,
        delimiter=";",
        quotechar='"',
        quoting=(
            csv.QUOTE_MINIMAL
        ),
        lineterminator="\n",
    )


# ============================================================
# EXPORT DÉTAILLÉ
# ============================================================


def build_history_csv_response(
    *,
    user,
    query_params,
) -> HttpResponse:
    """
    Exporte toutes les prédictions correspondant
    aux filtres actifs.

    La pagination HTML n'est pas appliquée.
    """

    (
        _,
        queryset,
        _,
    ) = (
        get_filtered_history_queryset(
            user=user,
            query_params=query_params,
        )
    )

    response = (
        _build_csv_response(
            filename_prefix=(
                "predictai-historique"
            )
        )
    )

    writer = (
        _get_writer(
            response
        )
    )

    writer.writerow(
        [
            "ID",
            "Date",
            "Source",
            "Fichier Batch",
            "Décision",
            (
                "Probabilité "
                "de churn (%)"
            ),
            "Risque",
            "Modèle",
            "Version",
            "Seuil (%)",
            "Genre",
            "Senior",
            "Ancienneté (mois)",
            "Contrat",
            "Internet",
            "Mode de paiement",
            "Frais mensuels",
            "Montant total",
        ]
    )

    for prediction in (
        queryset.iterator(
            chunk_size=500
        )
    ):
        input_data = (
            prediction.input_data
            if isinstance(
                prediction.input_data,
                dict,
            )
            else {}
        )

        batch_filename = ""

        if prediction.batch:
            batch_filename = (
                prediction.batch
                .original_filename
            )

        source = (
            "CSV"
            if prediction.batch
            else "Manuel"
        )

        created_at = (
            timezone.localtime(
                prediction.created_at
            )
            .strftime(
                "%d/%m/%Y %H:%M:%S"
            )
        )

        writer.writerow(
            [
                prediction.pk,
                created_at,
                source,
                safe_csv_cell(
                    batch_filename
                ),
                safe_csv_cell(
                    prediction
                    .prediction_display_fr
                ),
                prediction.probability_percent,
                safe_csv_cell(
                    prediction
                    .get_risk_level_display()
                ),
                safe_csv_cell(
                    prediction.model_name
                ),
                safe_csv_cell(
                    prediction.model_version
                ),
                round(
                    prediction.threshold
                    * 100,
                    2,
                ),
                safe_csv_cell(
                    input_data.get(
                        "gender",
                        "",
                    )
                ),
                safe_csv_cell(
                    input_data.get(
                        "SeniorCitizen",
                        "",
                    )
                ),
                safe_csv_cell(
                    input_data.get(
                        "tenure",
                        "",
                    )
                ),
                safe_csv_cell(
                    input_data.get(
                        "Contract",
                        "",
                    )
                ),
                safe_csv_cell(
                    input_data.get(
                        "InternetService",
                        "",
                    )
                ),
                safe_csv_cell(
                    input_data.get(
                        "PaymentMethod",
                        "",
                    )
                ),
                safe_csv_cell(
                    input_data.get(
                        "MonthlyCharges",
                        "",
                    )
                ),
                safe_csv_cell(
                    input_data.get(
                        "TotalCharges",
                        "",
                    )
                ),
            ]
        )

    return response


# ============================================================
# EXPORT ANALYTIQUE
# ============================================================


def build_history_analytics_csv_response(
    *,
    user,
    query_params,
) -> HttpResponse:
    """
    Génère un rapport CSV synthétique sur
    exactement le même périmètre que
    l'historique filtré.
    """

    (
        _,
        queryset,
        filters,
    ) = (
        get_filtered_history_queryset(
            user=user,
            query_params=query_params,
        )
    )

    stats = (
        get_history_statistics(
            queryset=queryset
        )
    )

    response = (
        _build_csv_response(
            filename_prefix=(
                "predictai-analyse-historique"
            )
        )
    )

    writer = (
        _get_writer(
            response
        )
    )

    writer.writerow(
        [
            "Section",
            "Indicateur",
            "Valeur",
        ]
    )

    # --------------------------------------------------------
    # FILTRES
    # --------------------------------------------------------

    writer.writerow(
        [
            "Filtres",
            "Recherche",
            safe_csv_cell(
                filters.q
            ),
        ]
    )

    writer.writerow(
        [
            "Filtres",
            "Risque",
            filters.risk,
        ]
    )

    writer.writerow(
        [
            "Filtres",
            "Décision",
            filters.decision,
        ]
    )

    writer.writerow(
        [
            "Filtres",
            "Source",
            filters.source,
        ]
    )

    writer.writerow(
        [
            "Filtres",
            "Date début",
            filters.date_from_value,
        ]
    )

    writer.writerow(
        [
            "Filtres",
            "Date fin",
            filters.date_to_value,
        ]
    )

    writer.writerow(
        [
            "Filtres",
            "Probabilité min (%)",
            filters.min_probability_value,
        ]
    )

    writer.writerow(
        [
            "Filtres",
            "Probabilité max (%)",
            filters.max_probability_value,
        ]
    )

    writer.writerow(
        [
            "Filtres",
            "Version modèle",
            safe_csv_cell(
                filters.model_version
            ),
        ]
    )

    # --------------------------------------------------------
    # SYNTHÈSE
    # --------------------------------------------------------

    summary_rows = [
        (
            "Total prédictions",
            stats[
                "total"
            ],
        ),
        (
            "Départs probables",
            stats[
                "churn_count"
            ],
        ),
        (
            "Taux de churn (%)",
            stats[
                "churn_rate"
            ],
        ),
        (
            "Clients susceptibles de rester",
            stats[
                "no_churn_count"
            ],
        ),
        (
            "Probabilité moyenne (%)",
            stats[
                "average_probability_percent"
            ],
        ),
    ]

    for (
        label,
        value,
    ) in summary_rows:
        writer.writerow(
            [
                "Synthèse",
                label,
                value,
            ]
        )

    # --------------------------------------------------------
    # RISQUE
    # --------------------------------------------------------

    risk_rows = [
        (
            "Faible - nombre",
            stats[
                "low_risk_count"
            ],
        ),
        (
            "Faible - part (%)",
            stats[
                "low_risk_percent"
            ],
        ),
        (
            "Modéré - nombre",
            stats[
                "medium_risk_count"
            ],
        ),
        (
            "Modéré - part (%)",
            stats[
                "medium_risk_percent"
            ],
        ),
        (
            "Élevé - nombre",
            stats[
                "high_risk_count"
            ],
        ),
        (
            "Élevé - part (%)",
            stats[
                "high_risk_percent"
            ],
        ),
    ]

    for (
        label,
        value,
    ) in risk_rows:
        writer.writerow(
            [
                "Risques",
                label,
                value,
            ]
        )

    # --------------------------------------------------------
    # SOURCES
    # --------------------------------------------------------

    source_rows = [
        (
            "Manuel - nombre",
            stats[
                "manual_count"
            ],
        ),
        (
            "Manuel - part (%)",
            stats[
                "manual_percent"
            ],
        ),
        (
            "CSV - nombre",
            stats[
                "batch_count"
            ],
        ),
        (
            "CSV - part (%)",
            stats[
                "batch_percent"
            ],
        ),
    ]

    for (
        label,
        value,
    ) in source_rows:
        writer.writerow(
            [
                "Sources",
                label,
                value,
            ]
        )

    # --------------------------------------------------------
    # MODÈLES
    # --------------------------------------------------------

    model_rows = (
        queryset.values(
            "model_name",
            "model_version",
        )
        .annotate(
            total_count=Count(
                "id"
            ),
            churn_count=Count(
                "id",
                filter=Q(
                    prediction=(
                        Prediction
                        .PREDICTION_CHURN
                    )
                ),
            ),
            average_probability=Avg(
                "churn_probability"
            ),
        )
        .order_by(
            "-total_count",
            "model_name",
            "model_version",
        )
    )

    for row in model_rows:
        model_label = (
            f"{row['model_name']} "
            f"v{row['model_version']}"
        )

        average_probability = (
            float(
                row[
                    "average_probability"
                ]
                or 0
            )
            * 100
        )

        writer.writerow(
            [
                "Modèles",
                safe_csv_cell(
                    model_label
                ),
                (
                    f"{row['total_count']} "
                    "prédiction(s)"
                ),
            ]
        )

        writer.writerow(
            [
                "Modèles",
                (
                    safe_csv_cell(
                        model_label
                    )
                    + " - churn"
                ),
                row[
                    "churn_count"
                ],
            ]
        )

        writer.writerow(
            [
                "Modèles",
                (
                    safe_csv_cell(
                        model_label
                    )
                    + " - probabilité "
                    "moyenne (%)"
                ),
                round(
                    average_probability,
                    2,
                ),
            ]
        )

    return response