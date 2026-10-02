from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Mapping

from django.db.models import (
    Avg,
    Count,
    Max,
    Q,
    QuerySet,
    Sum,
)
from django.db.models.functions import (
    TruncDate,
)
from django.utils import timezone

from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


# ============================================================
# CONSTANTES
# ============================================================


DEFAULT_ACTIVITY_DAYS = 7

DEFAULT_RECENT_LIMIT = 5


# ============================================================
# FILTRES DISPONIBLES
# ============================================================


PERIOD_7_DAYS = "7"
PERIOD_30_DAYS = "30"
PERIOD_90_DAYS = "90"
PERIOD_ALL = "all"

VALID_PERIODS = {
    PERIOD_7_DAYS,
    PERIOD_30_DAYS,
    PERIOD_90_DAYS,
    PERIOD_ALL,
}


SOURCE_ALL = "all"
SOURCE_MANUAL = "manual"
SOURCE_BATCH = "batch"

VALID_SOURCES = {
    SOURCE_ALL,
    SOURCE_MANUAL,
    SOURCE_BATCH,
}


RISK_ALL = "all"
RISK_LOW = "low"
RISK_MEDIUM = "medium"
RISK_HIGH = "high"

VALID_RISKS = {
    RISK_ALL,
    RISK_LOW,
    RISK_MEDIUM,
    RISK_HIGH,
}


# ============================================================
# OBJET DE FILTRES
# ============================================================


@dataclass(
    frozen=True
)
class DashboardFilters:
    """
    Représente les filtres actifs
    du tableau de bord.

    Les valeurs stockées ici sont
    toujours validées.
    """

    period: str = PERIOD_7_DAYS
    source: str = SOURCE_ALL
    risk: str = RISK_ALL

    @property
    def has_active_filters(
        self,
    ) -> bool:
        """
        Indique si l'utilisateur a choisi
        une valeur différente des valeurs
        par défaut.
        """

        return (
            self.period
            != PERIOD_7_DAYS
            or self.source
            != SOURCE_ALL
            or self.risk
            != RISK_ALL
        )

    @property
    def period_days(
        self,
    ) -> int | None:
        """
        Retourne le nombre de jours
        correspondant à la période.

        None signifie :
        toute la période disponible.
        """

        mapping = {
            PERIOD_7_DAYS: 7,
            PERIOD_30_DAYS: 30,
            PERIOD_90_DAYS: 90,
            PERIOD_ALL: None,
        }

        return mapping[
            self.period
        ]

    @property
    def period_label(
        self,
    ) -> str:
        """
        Libellé français de la période.
        """

        labels = {
            PERIOD_7_DAYS: (
                "7 derniers jours"
            ),
            PERIOD_30_DAYS: (
                "30 derniers jours"
            ),
            PERIOD_90_DAYS: (
                "90 derniers jours"
            ),
            PERIOD_ALL: (
                "Toute la période"
            ),
        }

        return labels[
            self.period
        ]

    @property
    def source_label(
        self,
    ) -> str:
        """
        Libellé français de l'origine.
        """

        labels = {
            SOURCE_ALL: (
                "Toutes les sources"
            ),
            SOURCE_MANUAL: (
                "Manuel"
            ),
            SOURCE_BATCH: (
                "CSV"
            ),
        }

        return labels[
            self.source
        ]

    @property
    def risk_label(
        self,
    ) -> str:
        """
        Libellé français du risque.
        """

        labels = {
            RISK_ALL: (
                "Tous les risques"
            ),
            RISK_LOW: (
                "Risque faible"
            ),
            RISK_MEDIUM: (
                "Risque modéré"
            ),
            RISK_HIGH: (
                "Risque élevé"
            ),
        }

        return labels[
            self.risk
        ]


# ============================================================
# POURCENTAGES
# ============================================================


def calculate_percentage(
    part: int | float,
    total: int | float,
) -> float:
    """
    Retourne un pourcentage arrondi
    à deux décimales.
    """

    if total <= 0:
        return 0.0

    return round(
        (
            float(part)
            / float(total)
        )
        * 100,
        2,
    )


# ============================================================
# NORMALISATION DES FILTRES
# ============================================================


def parse_dashboard_filters(
    query_params: Mapping[str, Any]
    | None,
) -> DashboardFilters:
    """
    Transforme les paramètres GET en
    filtres sûrs et validés.

    Une valeur inconnue ne provoque pas
    d'erreur HTTP : la valeur par défaut
    est utilisée.
    """

    if query_params is None:
        query_params = {}

    period = str(
        query_params.get(
            "period",
            PERIOD_7_DAYS,
        )
        or PERIOD_7_DAYS
    ).strip().lower()

    source = str(
        query_params.get(
            "source",
            SOURCE_ALL,
        )
        or SOURCE_ALL
    ).strip().lower()

    risk = str(
        query_params.get(
            "risk",
            RISK_ALL,
        )
        or RISK_ALL
    ).strip().lower()

    if period not in VALID_PERIODS:
        period = (
            PERIOD_7_DAYS
        )

    if source not in VALID_SOURCES:
        source = (
            SOURCE_ALL
        )

    if risk not in VALID_RISKS:
        risk = (
            RISK_ALL
        )

    return DashboardFilters(
        period=period,
        source=source,
        risk=risk,
    )


# ============================================================
# DATE DE DÉBUT
# ============================================================


def get_filter_start_date(
    *,
    filters: DashboardFilters,
) -> date | None:
    """
    Calcule la première date incluse
    dans le filtre temporel.

    None correspond à "toute la période".
    """

    days = (
        filters.period_days
    )

    if days is None:
        return None

    today = (
        timezone.localdate()
    )

    return (
        today
        - timedelta(
            days=(
                days
                - 1
            )
        )
    )


# ============================================================
# QUERYSET UTILISATEUR - PRÉDICTIONS
# ============================================================


def get_user_predictions(
    *,
    user,
) -> QuerySet:
    """
    Retourne exclusivement les prédictions
    appartenant à l'utilisateur connecté.
    """

    return (
        Prediction.objects
        .filter(
            user=user
        )
    )


# ============================================================
# APPLICATION DES FILTRES AUX PRÉDICTIONS
# ============================================================


def apply_prediction_filters(
    *,
    predictions: QuerySet,
    filters: DashboardFilters,
) -> QuerySet:
    """
    Applique :
    - la période ;
    - la source ;
    - le niveau de risque.
    """

    queryset = predictions

    # --------------------------------------------------------
    # PÉRIODE
    # --------------------------------------------------------

    start_date = (
        get_filter_start_date(
            filters=filters
        )
    )

    if start_date is not None:
        queryset = (
            queryset.filter(
                created_at__date__gte=(
                    start_date
                )
            )
        )

    # --------------------------------------------------------
    # SOURCE
    # --------------------------------------------------------

    if (
        filters.source
        == SOURCE_MANUAL
    ):
        queryset = (
            queryset.filter(
                batch__isnull=True
            )
        )

    elif (
        filters.source
        == SOURCE_BATCH
    ):
        queryset = (
            queryset.filter(
                batch__isnull=False
            )
        )

    # --------------------------------------------------------
    # RISQUE
    # --------------------------------------------------------

    risk_mapping = {
        RISK_LOW: (
            Prediction.RISK_LOW
        ),
        RISK_MEDIUM: (
            Prediction.RISK_MEDIUM
        ),
        RISK_HIGH: (
            Prediction.RISK_HIGH
        ),
    }

    if (
        filters.risk
        in risk_mapping
    ):
        queryset = (
            queryset.filter(
                risk_level=(
                    risk_mapping[
                        filters.risk
                    ]
                )
            )
        )

    return queryset


# ============================================================
# STATISTIQUES DES PRÉDICTIONS
# ============================================================


def get_prediction_statistics(
    *,
    predictions: QuerySet,
) -> dict[str, Any]:
    """
    Calcule les KPI du QuerySet déjà
    filtré.
    """

    stats = (
        predictions.aggregate(
            total=Count(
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
            no_churn_count=Count(
                "id",
                filter=Q(
                    prediction=(
                        Prediction
                        .PREDICTION_NO_CHURN
                    )
                ),
            ),
            average_probability=Avg(
                "churn_probability"
            ),
            low_risk_count=Count(
                "id",
                filter=Q(
                    risk_level=(
                        Prediction
                        .RISK_LOW
                    )
                ),
            ),
            medium_risk_count=Count(
                "id",
                filter=Q(
                    risk_level=(
                        Prediction
                        .RISK_MEDIUM
                    )
                ),
            ),
            high_risk_count=Count(
                "id",
                filter=Q(
                    risk_level=(
                        Prediction
                        .RISK_HIGH
                    )
                ),
            ),
        )
    )

    total_predictions = (
        stats[
            "total"
        ]
        or 0
    )

    churn_count = (
        stats[
            "churn_count"
        ]
        or 0
    )

    no_churn_count = (
        stats[
            "no_churn_count"
        ]
        or 0
    )

    average_probability = float(
        stats[
            "average_probability"
        ]
        or 0
    )

    low_risk_count = (
        stats[
            "low_risk_count"
        ]
        or 0
    )

    medium_risk_count = (
        stats[
            "medium_risk_count"
        ]
        or 0
    )

    high_risk_count = (
        stats[
            "high_risk_count"
        ]
        or 0
    )

    return {
    "total_predictions": (
        total_predictions
    ),
    "churn_count": (
        churn_count
    ),
    "no_churn_count": (
        no_churn_count
    ),
    "churn_rate": (
        calculate_percentage(
            churn_count,
            total_predictions,
        )
    ),
    "no_churn_rate": (
        calculate_percentage(
            no_churn_count,
            total_predictions,
        )
    ),
    "average_probability_percent": (
        round(
            average_probability
            * 100,
            2,
        )
    ),
    "low_risk_count": (
        low_risk_count
    ),
    "medium_risk_count": (
        medium_risk_count
    ),
    "high_risk_count": (
        high_risk_count
    ),
    "low_risk_percent": (
        calculate_percentage(
            low_risk_count,
            total_predictions,
        )
    ),
    "medium_risk_percent": (
        calculate_percentage(
            medium_risk_count,
            total_predictions,
        )
    ),
    "high_risk_percent": (
        calculate_percentage(
            high_risk_count,
            total_predictions,
        )
    ),
}

def get_risk_analysis(
    *,
    prediction_stats: dict[str, Any],
) -> dict[str, Any]:
    """
    Produit des indicateurs dérivés permettant
    de mieux interpréter la distribution des
    niveaux de risque.

    Aucun nouveau calcul ML n'est effectué :
    les données sont dérivées uniquement des
    prédictions déjà filtrées.
    """

    total_predictions = int(
        prediction_stats[
            "total_predictions"
        ]
    )

    low_count = int(
        prediction_stats[
            "low_risk_count"
        ]
    )

    medium_count = int(
        prediction_stats[
            "medium_risk_count"
        ]
    )

    high_count = int(
        prediction_stats[
            "high_risk_count"
        ]
    )

    # ========================================================
    # RISQUE MODÉRÉ OU ÉLEVÉ
    # ========================================================

    medium_or_high_count = (
        medium_count
        + high_count
    )

    medium_or_high_percent = (
        calculate_percentage(
            medium_or_high_count,
            total_predictions,
        )
    )

    # ========================================================
    # NIVEAU DOMINANT
    # ========================================================

    levels = [
        {
            "key": "low",
            "label": "Risque faible",
            "count": low_count,
            "percent": (
                prediction_stats[
                    "low_risk_percent"
                ]
            ),
            "badge_class": (
                "text-bg-success"
            ),
            "icon": (
                "bi-shield-check"
            ),
        },
        {
            "key": "medium",
            "label": "Risque modéré",
            "count": medium_count,
            "percent": (
                prediction_stats[
                    "medium_risk_percent"
                ]
            ),
            "badge_class": (
                "text-bg-warning"
            ),
            "icon": (
                "bi-exclamation-circle"
            ),
        },
        {
            "key": "high",
            "label": "Risque élevé",
            "count": high_count,
            "percent": (
                prediction_stats[
                    "high_risk_percent"
                ]
            ),
            "badge_class": (
                "text-bg-danger"
            ),
            "icon": (
                "bi-exclamation-triangle"
            ),
        },
    ]

    if total_predictions == 0:
        dominant_risk = {
            "key": None,
            "label": (
                "Aucune donnée"
            ),
            "count": 0,
            "percent": 0.0,
            "badge_class": (
                "text-bg-secondary"
            ),
            "icon": (
                "bi-dash-circle"
            ),
        }

        dominant_risk_is_tie = False

    else:
        maximum_count = max(
            level[
                "count"
            ]
            for level
            in levels
        )

        dominant_levels = [
            level
            for level
            in levels
            if (
                level[
                    "count"
                ]
                == maximum_count
            )
        ]

        dominant_risk_is_tie = (
            len(
                dominant_levels
            )
            > 1
        )

        if dominant_risk_is_tie:
            dominant_risk = {
                "key": "tie",
                "label": (
                    "Plusieurs niveaux"
                ),
                "count": (
                    maximum_count
                ),
                "percent": (
                    calculate_percentage(
                        maximum_count,
                        total_predictions,
                    )
                ),
                "badge_class": (
                    "text-bg-secondary"
                ),
                "icon": (
                    "bi-distribute-horizontal"
                ),
            }

        else:
            dominant_risk = (
                dominant_levels[
                    0
                ]
            )

    # ========================================================
    # COMPARAISON ÉLEVÉ VS FAIBLE
    # ========================================================

    high_low_difference = (
        high_count
        - low_count
    )

    if (
        high_low_difference
        > 0
    ):
        high_low_comparison = (
            "high"
        )

        high_low_difference_abs = (
            high_low_difference
        )

    elif (
        high_low_difference
        < 0
    ):
        high_low_comparison = (
            "low"
        )

        high_low_difference_abs = abs(
            high_low_difference
        )

    else:
        high_low_comparison = (
            "equal"
        )

        high_low_difference_abs = 0

    return {
        "medium_or_high_risk_count": (
            medium_or_high_count
        ),
        "medium_or_high_risk_percent": (
            medium_or_high_percent
        ),
        "dominant_risk": (
            dominant_risk
        ),
        "dominant_risk_is_tie": (
            dominant_risk_is_tie
        ),
        "high_low_comparison": (
            high_low_comparison
        ),
        "high_low_difference_abs": (
            high_low_difference_abs
        ),
    }

# ============================================================
# ORIGINE DES PRÉDICTIONS
# ============================================================


def get_prediction_source_statistics(
    *,
    predictions: QuerySet,
) -> dict[str, int | float]:
    """
    Calcule l'origine des prédictions
    dans le QuerySet filtré ainsi que
    la part représentée par chaque source.
    """

    individual_prediction_count = (
        predictions.filter(
            batch__isnull=True
        ).count()
    )

    batch_prediction_count = (
        predictions.filter(
            batch__isnull=False
        ).count()
    )

    total = (
        individual_prediction_count
        + batch_prediction_count
    )

    return {
        "individual_prediction_count": (
            individual_prediction_count
        ),
        "batch_prediction_count": (
            batch_prediction_count
        ),
        "individual_prediction_percent": (
            calculate_percentage(
                individual_prediction_count,
                total,
            )
        ),
        "batch_prediction_percent": (
            calculate_percentage(
                batch_prediction_count,
                total,
            )
        ),
    }

def get_prediction_source_analysis(
    *,
    predictions: QuerySet,
) -> dict[str, Any]:
    """
    Compare descriptivement les prédictions
    manuelles et celles issues des imports CSV.

    Les statistiques sont calculées uniquement
    sur le QuerySet déjà filtré du dashboard.
    """

    stats = (
        predictions.aggregate(
            # ==============================================
            # MANUEL
            # ==============================================

            manual_total=Count(
                "id",
                filter=Q(
                    batch__isnull=True
                ),
            ),
            manual_churn=Count(
                "id",
                filter=Q(
                    batch__isnull=True,
                    prediction=(
                        Prediction
                        .PREDICTION_CHURN
                    ),
                ),
            ),
            manual_average_probability=Avg(
                "churn_probability",
                filter=Q(
                    batch__isnull=True
                ),
            ),
            manual_high_risk=Count(
                "id",
                filter=Q(
                    batch__isnull=True,
                    risk_level=(
                        Prediction
                        .RISK_HIGH
                    ),
                ),
            ),

            # ==============================================
            # CSV
            # ==============================================

            batch_total=Count(
                "id",
                filter=Q(
                    batch__isnull=False
                ),
            ),
            batch_churn=Count(
                "id",
                filter=Q(
                    batch__isnull=False,
                    prediction=(
                        Prediction
                        .PREDICTION_CHURN
                    ),
                ),
            ),
            batch_average_probability=Avg(
                "churn_probability",
                filter=Q(
                    batch__isnull=False
                ),
            ),
            batch_high_risk=Count(
                "id",
                filter=Q(
                    batch__isnull=False,
                    risk_level=(
                        Prediction
                        .RISK_HIGH
                    ),
                ),
            ),
        )
    )

    manual_total = (
        stats[
            "manual_total"
        ]
        or 0
    )

    batch_total = (
        stats[
            "batch_total"
        ]
        or 0
    )

    total = (
        manual_total
        + batch_total
    )

    # ========================================================
    # MANUEL
    # ========================================================

    manual_churn = (
        stats[
            "manual_churn"
        ]
        or 0
    )

    manual_high_risk = (
        stats[
            "manual_high_risk"
        ]
        or 0
    )

    manual_average_probability = float(
        stats[
            "manual_average_probability"
        ]
        or 0
    )

    manual = {
        "key": "manual",
        "label": "Manuel",
        "total": (
            manual_total
        ),
        "share_percent": (
            calculate_percentage(
                manual_total,
                total,
            )
        ),
        "churn_count": (
            manual_churn
        ),
        "churn_rate": (
            calculate_percentage(
                manual_churn,
                manual_total,
            )
        ),
        "average_probability_percent": (
            round(
                manual_average_probability
                * 100,
                2,
            )
        ),
        "high_risk_count": (
            manual_high_risk
        ),
        "high_risk_percent": (
            calculate_percentage(
                manual_high_risk,
                manual_total,
            )
        ),
    }

    # ========================================================
    # CSV
    # ========================================================

    batch_churn = (
        stats[
            "batch_churn"
        ]
        or 0
    )

    batch_high_risk = (
        stats[
            "batch_high_risk"
        ]
        or 0
    )

    batch_average_probability = float(
        stats[
            "batch_average_probability"
        ]
        or 0
    )

    batch = {
        "key": "batch",
        "label": "CSV",
        "total": (
            batch_total
        ),
        "share_percent": (
            calculate_percentage(
                batch_total,
                total,
            )
        ),
        "churn_count": (
            batch_churn
        ),
        "churn_rate": (
            calculate_percentage(
                batch_churn,
                batch_total,
            )
        ),
        "average_probability_percent": (
            round(
                batch_average_probability
                * 100,
                2,
            )
        ),
        "high_risk_count": (
            batch_high_risk
        ),
        "high_risk_percent": (
            calculate_percentage(
                batch_high_risk,
                batch_total,
            )
        ),
    }

    # ========================================================
    # COMPARAISON DISPONIBLE ?
    # ========================================================

    comparison_available = (
        manual_total > 0
        and batch_total > 0
    )

    # ========================================================
    # ÉCART DU TAUX DE CHURN
    # ========================================================

    churn_rate_gap = round(
        abs(
            manual[
                "churn_rate"
            ]
            - batch[
                "churn_rate"
            ]
        ),
        2,
    )

    if not comparison_available:
        churn_rate_higher_source = None

    elif (
        manual[
            "churn_rate"
        ]
        > batch[
            "churn_rate"
        ]
    ):
        churn_rate_higher_source = (
            "manual"
        )

    elif (
        batch[
            "churn_rate"
        ]
        > manual[
            "churn_rate"
        ]
    ):
        churn_rate_higher_source = (
            "batch"
        )

    else:
        churn_rate_higher_source = (
            "equal"
        )

    # ========================================================
    # ÉCART DE PROBABILITÉ MOYENNE
    # ========================================================

    average_probability_gap = round(
        abs(
            manual[
                "average_probability_percent"
            ]
            - batch[
                "average_probability_percent"
            ]
        ),
        2,
    )

    if not comparison_available:
        probability_higher_source = None

    elif (
        manual[
            "average_probability_percent"
        ]
        > batch[
            "average_probability_percent"
        ]
    ):
        probability_higher_source = (
            "manual"
        )

    elif (
        batch[
            "average_probability_percent"
        ]
        > manual[
            "average_probability_percent"
        ]
    ):
        probability_higher_source = (
            "batch"
        )

    else:
        probability_higher_source = (
            "equal"
        )

    # ========================================================
    # ÉCART RISQUE ÉLEVÉ
    # ========================================================

    high_risk_gap = round(
        abs(
            manual[
                "high_risk_percent"
            ]
            - batch[
                "high_risk_percent"
            ]
        ),
        2,
    )

    return {
        "manual": (
            manual
        ),
        "batch": (
            batch
        ),
        "comparison_available": (
            comparison_available
        ),
        "churn_rate_gap": (
            churn_rate_gap
        ),
        "churn_rate_higher_source": (
            churn_rate_higher_source
        ),
        "average_probability_gap": (
            average_probability_gap
        ),
        "probability_higher_source": (
            probability_higher_source
        ),
        "high_risk_gap": (
            high_risk_gap
        ),
    }

# ============================================================
# PÉRIODE DU GRAPHIQUE
# ============================================================


def get_activity_start_date(
    *,
    predictions: QuerySet,
    filters: DashboardFilters,
) -> date:
    """
    Détermine la première date du graphique.

    Pour 7/30/90 jours, elle correspond au
    filtre temporel.

    Pour "tout", elle correspond à la date
    de la première prédiction disponible.
    """

    filtered_start_date = (
        get_filter_start_date(
            filters=filters
        )
    )

    if filtered_start_date is not None:
        return filtered_start_date

    first_created_at = (
        predictions
        .order_by(
            "created_at"
        )
        .values_list(
            "created_at",
            flat=True,
        )
        .first()
    )

    if first_created_at is None:
        return (
            timezone.localdate()
        )

    if timezone.is_aware(
        first_created_at
    ):
        first_created_at = (
            timezone.localtime(
                first_created_at
            )
        )

    return (
        first_created_at.date()
    )


# ============================================================
# ACTIVITÉ TEMPORELLE
# ============================================================


def get_prediction_activity(
    *,
    predictions: QuerySet,
    filters: DashboardFilters,
) -> list[dict[str, Any]]:
    """
    Produit une série quotidienne continue
    correspondant à la période sélectionnée.
    """

    today = (
        timezone.localdate()
    )

    start_date = (
        get_activity_start_date(
            predictions=predictions,
            filters=filters,
        )
    )

    if start_date > today:
        start_date = today

    daily_rows = (
        predictions.filter(
            created_at__date__gte=(
                start_date
            ),
            created_at__date__lte=(
                today
            ),
        )
        .annotate(
            day=TruncDate(
                "created_at"
            )
        )
        .values(
            "day"
        )
        .annotate(
            total=Count(
                "id"
            ),
            churn=Count(
                "id",
                filter=Q(
                    prediction=(
                        Prediction
                        .PREDICTION_CHURN
                    )
                ),
            ),
        )
        .order_by(
            "day"
        )
    )

    daily_lookup = {
        row[
            "day"
        ]: row
        for row
        in daily_rows
    }

    day_count = (
        today
        - start_date
    ).days + 1

    activity = []

    for offset in range(
        day_count
    ):
        day = (
            start_date
            + timedelta(
                days=offset
            )
        )

        row = (
            daily_lookup.get(
                day,
                {},
            )
        )

        activity.append(
            {
                "date": day,
                "total": (
                    row.get(
                        "total",
                        0,
                    )
                ),
                "churn": (
                    row.get(
                        "churn",
                        0,
                    )
                ),
            }
        )

    max_daily_total = max(
        (
            item[
                "total"
            ]
            for item
            in activity
        ),
        default=0,
    )

    for item in activity:
        if max_daily_total:
            item[
                "bar_percent"
            ] = round(
                (
                    item[
                        "total"
                    ]
                    / max_daily_total
                )
                * 100,
                2,
            )

        else:
            item[
                "bar_percent"
            ] = 0

    return activity


# ============================================================
# PRÉDICTIONS RÉCENTES
# ============================================================


def get_recent_predictions(
    *,
    predictions: QuerySet,
    limit: int = DEFAULT_RECENT_LIMIT,
) -> QuerySet:
    """
    Retourne les prédictions récentes
    après application des filtres.
    """

    if limit <= 0:
        raise ValueError(
            "limit doit être "
            "strictement positif."
        )

    return (
        predictions
        .select_related(
            "batch"
        )
        .order_by(
            "-created_at"
        )[:limit]
    )


# ============================================================
# QUERYSET UTILISATEUR - BATCHS
# ============================================================


def get_user_batches(
    *,
    user,
) -> QuerySet:
    """
    Retourne les Batchs de l'utilisateur.
    """

    return (
        PredictionBatch.objects
        .filter(
            user=user
        )
    )


# ============================================================
# FILTRE TEMPOREL DES BATCHS
# ============================================================


def apply_batch_filters(
    *,
    batches: QuerySet,
    filters: DashboardFilters,
) -> QuerySet:
    """
    Les filtres source et risque concernent
    les prédictions.

    Pour les Batchs, seule la période
    temporelle est appliquée.
    """

    start_date = (
        get_filter_start_date(
            filters=filters
        )
    )

    if start_date is not None:
        batches = (
            batches.filter(
                created_at__date__gte=(
                    start_date
                )
            )
        )

    return batches


# ============================================================
# STATISTIQUES DES BATCHS
# ============================================================

def get_batch_statistics(
    *,
    batches: QuerySet,
) -> dict[str, Any]:
    """
    Calcule les statistiques opérationnelles
    des imports CSV.

    Le QuerySet reçu est déjà limité :
    - à l'utilisateur connecté ;
    - à la période sélectionnée.
    """

    stats = (
        batches.aggregate(
            # ==============================================
            # LOTS
            # ==============================================

            total_batches_count=Count(
                "id"
            ),

            completed_batches_count=Count(
                "id",
                filter=Q(
                    status=(
                        PredictionBatch
                        .STATUS_COMPLETED
                    )
                ),
            ),

            failed_batches_count=Count(
                "id",
                filter=Q(
                    status=(
                        PredictionBatch
                        .STATUS_FAILED
                    )
                ),
            ),

            pending_batches_count=Count(
                "id",
                filter=Q(
                    status=(
                        PredictionBatch
                        .STATUS_PENDING
                    )
                ),
            ),

            processing_batches_count=Count(
                "id",
                filter=Q(
                    status=(
                        PredictionBatch
                        .STATUS_PROCESSING
                    )
                ),
            ),

            # ==============================================
            # LIGNES
            # ==============================================

            total_rows_sum=Sum(
                "total_rows"
            ),

            successful_rows_sum=Sum(
                "successful_rows"
            ),

            failed_rows_sum=Sum(
                "failed_rows"
            ),

            # ==============================================
            # PRÉDICTIONS
            # ==============================================

            churn_count_sum=Sum(
                "churn_count"
            ),

            no_churn_count_sum=Sum(
                "no_churn_count"
            ),

            # ==============================================
            # VOLUMÉTRIE
            # ==============================================

            average_rows=Avg(
                "total_rows"
            ),

            largest_rows=Max(
                "total_rows"
            ),
        )
    )

    # ========================================================
    # LOTS
    # ========================================================

    total_batches = (
        stats[
            "total_batches_count"
        ]
        or 0
    )

    completed_batches = (
        stats[
            "completed_batches_count"
        ]
        or 0
    )

    failed_batches = (
        stats[
            "failed_batches_count"
        ]
        or 0
    )

    pending_batches = (
        stats[
            "pending_batches_count"
        ]
        or 0
    )

    processing_batches_only = (
        stats[
            "processing_batches_count"
        ]
        or 0
    )

    processing_batches = (
        pending_batches
        + processing_batches_only
    )

    # ========================================================
    # LIGNES
    # ========================================================

    total_batch_rows = (
        stats[
            "total_rows_sum"
        ]
        or 0
    )

    successful_batch_rows = (
        stats[
            "successful_rows_sum"
        ]
        or 0
    )

    failed_batch_rows = (
        stats[
            "failed_rows_sum"
        ]
        or 0
    )

    # ========================================================
    # CHURN
    # ========================================================

    batch_churn_count = (
        stats[
            "churn_count_sum"
        ]
        or 0
    )

    batch_no_churn_count = (
        stats[
            "no_churn_count_sum"
        ]
        or 0
    )

    # ========================================================
    # VOLUMÉTRIE
    # ========================================================

    average_batch_rows = round(
        float(
            stats[
                "average_rows"
            ]
            or 0
        ),
        2,
    )

    largest_batch_rows = (
        stats[
            "largest_rows"
        ]
        or 0
    )

    # ========================================================
    # RÉSULTAT
    # ========================================================

    return {
        # ----------------------------------------------------
        # LOTS
        # ----------------------------------------------------

        "total_batches": (
            total_batches
        ),

        "completed_batches": (
            completed_batches
        ),

        "failed_batches": (
            failed_batches
        ),

        "pending_batches": (
            pending_batches
        ),

        "processing_batches": (
            processing_batches
        ),

        "processing_batches_only": (
            processing_batches_only
        ),

        "batch_completion_rate": (
            calculate_percentage(
                completed_batches,
                total_batches,
            )
        ),

        "batch_failure_rate": (
            calculate_percentage(
                failed_batches,
                total_batches,
            )
        ),

        "batch_active_rate": (
            calculate_percentage(
                processing_batches,
                total_batches,
            )
        ),

        # ----------------------------------------------------
        # LIGNES
        # ----------------------------------------------------

        "total_batch_rows": (
            total_batch_rows
        ),

        "successful_batch_rows": (
            successful_batch_rows
        ),

        "failed_batch_rows": (
            failed_batch_rows
        ),

        "batch_success_rate": (
            calculate_percentage(
                successful_batch_rows,
                total_batch_rows,
            )
        ),

        "batch_row_error_rate": (
            calculate_percentage(
                failed_batch_rows,
                total_batch_rows,
            )
        ),

        # ----------------------------------------------------
        # CHURN
        # ----------------------------------------------------

        "batch_churn_count": (
            batch_churn_count
        ),

        "batch_no_churn_count": (
            batch_no_churn_count
        ),

        "batch_churn_rate": (
            calculate_percentage(
                batch_churn_count,
                successful_batch_rows,
            )
        ),

        # ----------------------------------------------------
        # VOLUMÉTRIE
        # ----------------------------------------------------

        "average_batch_rows": (
            average_batch_rows
        ),

        "largest_batch_rows": (
            largest_batch_rows
        ),
    }     
def get_batch_prediction_analysis(
    *,
    batches: QuerySet,
) -> dict[str, Any]:
    """
    Analyse exclusivement les prédictions
    appartenant aux imports CSV sélectionnés.

    Cela permet de distinguer :

    - les performances opérationnelles
      des imports ;

    - les résultats produits par le modèle
      sur les clients importés.
    """

    predictions = (
        Prediction.objects
        .filter(
            batch__in=batches
        )
    )

    stats = (
        predictions.aggregate(
            total=Count(
                "id"
            ),

            churn=Count(
                "id",
                filter=Q(
                    prediction=(
                        Prediction
                        .PREDICTION_CHURN
                    )
                ),
            ),

            no_churn=Count(
                "id",
                filter=Q(
                    prediction=(
                        Prediction
                        .PREDICTION_NO_CHURN
                    )
                ),
            ),

            average_probability=Avg(
                "churn_probability"
            ),

            low_risk=Count(
                "id",
                filter=Q(
                    risk_level=(
                        Prediction
                        .RISK_LOW
                    )
                ),
            ),

            medium_risk=Count(
                "id",
                filter=Q(
                    risk_level=(
                        Prediction
                        .RISK_MEDIUM
                    )
                ),
            ),

            high_risk=Count(
                "id",
                filter=Q(
                    risk_level=(
                        Prediction
                        .RISK_HIGH
                    )
                ),
            ),
        )
    )

    total = (
        stats[
            "total"
        ]
        or 0
    )

    churn = (
        stats[
            "churn"
        ]
        or 0
    )

    no_churn = (
        stats[
            "no_churn"
        ]
        or 0
    )

    low_risk = (
        stats[
            "low_risk"
        ]
        or 0
    )

    medium_risk = (
        stats[
            "medium_risk"
        ]
        or 0
    )

    high_risk = (
        stats[
            "high_risk"
        ]
        or 0
    )

    average_probability = float(
        stats[
            "average_probability"
        ]
        or 0
    )

    return {
        "total_predictions": (
            total
        ),

        "churn_count": (
            churn
        ),

        "no_churn_count": (
            no_churn
        ),

        "churn_rate": (
            calculate_percentage(
                churn,
                total,
            )
        ),

        "average_probability_percent": (
            round(
                average_probability
                * 100,
                2,
            )
        ),

        "low_risk_count": (
            low_risk
        ),

        "low_risk_percent": (
            calculate_percentage(
                low_risk,
                total,
            )
        ),

        "medium_risk_count": (
            medium_risk
        ),

        "medium_risk_percent": (
            calculate_percentage(
                medium_risk,
                total,
            )
        ),

        "high_risk_count": (
            high_risk
        ),

        "high_risk_percent": (
            calculate_percentage(
                high_risk,
                total,
            )
        ),
    }    

# ============================================================
# BATCHS RÉCENTS
# ============================================================


def get_recent_batches(
    *,
    batches: QuerySet,
    limit: int = DEFAULT_RECENT_LIMIT,
) -> QuerySet:
    """
    Retourne les Batchs récents
    de la période sélectionnée.
    """

    if limit <= 0:
        raise ValueError(
            "limit doit être "
            "strictement positif."
        )

    return (
        batches
        .order_by(
            "-created_at"
        )[:limit]
    )


# ============================================================
# DONNÉES GRAPHIQUES
# ============================================================


def build_dashboard_chart_data(
    *,
    prediction_stats: dict[str, Any],
    source_stats: dict[str, int | float],
    activity: list[dict[str, Any]],
    batch_stats: dict[str, Any],
    batch_prediction_analysis: (
        dict[str, Any]
        | None
    ) = None,
) -> dict[str, dict[str, Any]]:
    """
    Prépare toutes les structures de données
    utilisées par les graphiques du dashboard.

    Ces données restent indépendantes de
    Plotly afin de conserver une séparation
    claire entre la logique métier et la
    visualisation JavaScript.
    """

    # ========================================================
    # NIVEAUX DE RISQUE
    # ========================================================

    risk_chart = {
        "labels": [
            "Risque faible",
            "Risque modéré",
            "Risque élevé",
        ],
        "values": [
            prediction_stats[
                "low_risk_count"
            ],
            prediction_stats[
                "medium_risk_count"
            ],
            prediction_stats[
                "high_risk_count"
            ],
        ],
    }

    # ========================================================
    # DÉCISION DU MODÈLE
    # ========================================================

    prediction_decision_chart = {
        "labels": [
            "Départ probable",
            "Pas de départ probable",
        ],
        "values": [
            prediction_stats[
                "churn_count"
            ],
            prediction_stats[
                "no_churn_count"
            ],
        ],
    }

    # ========================================================
    # ACTIVITÉ TEMPORELLE
    # ========================================================

    activity_chart = {
        "labels": [
            item[
                "date"
            ].strftime(
                "%d/%m"
            )
            for item
            in activity
        ],
        "totals": [
            item[
                "total"
            ]
            for item
            in activity
        ],
        "churn": [
            item[
                "churn"
            ]
            for item
            in activity
        ],
    }

    # ========================================================
    # ORIGINE DES PRÉDICTIONS
    # ========================================================

    prediction_source_chart = {
        "labels": [
            "Manuel",
            "CSV",
        ],
        "values": [
            source_stats[
                "individual_prediction_count"
            ],
            source_stats[
                "batch_prediction_count"
            ],
        ],
    }

    # ========================================================
    # STATUT DES BATCHS
    # ========================================================

    batch_status_chart = {
        "labels": [
            "Terminés",
            "Échecs",
            "En attente",
            "En cours",
        ],
        "values": [
            batch_stats[
                "completed_batches"
            ],
            batch_stats[
                "failed_batches"
            ],
            batch_stats[
                "pending_batches"
            ],
            batch_stats[
                "processing_batches_only"
            ],
        ],
    }
    
    # ========================================================
    # RISQUE DES IMPORTS CSV
    # ========================================================

    if (
        batch_prediction_analysis
        is None
    ):
        batch_prediction_analysis = {
            "low_risk_count": 0,
            "medium_risk_count": 0,
            "high_risk_count": 0,
        }

    batch_risk_chart = {
        "labels": [
            "Risque faible",
            "Risque modéré",
            "Risque élevé",
        ],
        "values": [
            batch_prediction_analysis[
                "low_risk_count"
            ],
            batch_prediction_analysis[
                "medium_risk_count"
            ],
            batch_prediction_analysis[
                "high_risk_count"
            ],
        ],
    }

    # ========================================================
    # RÉSULTAT
    # ========================================================

    return {
        "risk_chart": (
            risk_chart
        ),
        "prediction_decision_chart": (
            prediction_decision_chart
        ),
        "activity_chart": (
            activity_chart
        ),
        "prediction_source_chart": (
            prediction_source_chart
        ),
        "batch_risk_chart": (
            batch_risk_chart
        ),
        "batch_status_chart": (
            batch_status_chart
        ),
    }

# ============================================================
# CONTEXTE COMPLET
# ============================================================


def build_dashboard_context(
    *,
    user,
    query_params: Mapping[str, Any]
    | None = None,
) -> dict[str, Any]:
    """
    Construit le contexte complet du
    dashboard avec les filtres actifs.
    """

    # --------------------------------------------------------
    # FILTRES
    # --------------------------------------------------------

    filters = (
        parse_dashboard_filters(
            query_params
        )
    )

    # --------------------------------------------------------
    # PRÉDICTIONS
    # --------------------------------------------------------

    base_predictions = (
        get_user_predictions(
            user=user
        )
    )

    predictions = (
        apply_prediction_filters(
            predictions=(
                base_predictions
            ),
            filters=filters,
        )
    )

    prediction_stats = (
        get_prediction_statistics(
            predictions=predictions
        )
    )
    
    risk_analysis = (
        get_risk_analysis(
            prediction_stats=(
                prediction_stats
            )
        )
    )

    source_stats = (
        get_prediction_source_statistics(
            predictions=predictions
        )
    )
    
    source_analysis = (
        get_prediction_source_analysis(
            predictions=predictions
        )
    )

    activity = (
        get_prediction_activity(
            predictions=predictions,
            filters=filters,
        )
    )

    recent_predictions = (
        get_recent_predictions(
            predictions=predictions,
            limit=DEFAULT_RECENT_LIMIT,
        )
    )

    # --------------------------------------------------------
    # BATCHS
    # --------------------------------------------------------

    base_batches = (
        get_user_batches(
            user=user
        )
    )

    batches = (
        apply_batch_filters(
            batches=base_batches,
            filters=filters,
        )
    )

    batch_stats = (
        get_batch_statistics(
            batches=batches
        )
    )
    
    batch_prediction_analysis = (
        get_batch_prediction_analysis(
            batches=batches
        )
    )

    recent_batches = (
        get_recent_batches(
            batches=batches,
            limit=DEFAULT_RECENT_LIMIT,
        )
    )

    # --------------------------------------------------------
    # GRAPHIQUES
    # --------------------------------------------------------

    chart_data = (
        build_dashboard_chart_data(
            prediction_stats=(
                prediction_stats
            ),
            source_stats=(
                source_stats
            ),
            activity=activity,
            batch_stats=(
                batch_stats
            ),
            batch_prediction_analysis=(
                batch_prediction_analysis
            ),
        )
    )

    return {
        # ----------------------------------------------------
        # FILTRES
        # ----------------------------------------------------

        "dashboard_filters": (
            filters
        ),
        "filters_active": (
            filters.has_active_filters
        ),
        "selected_period_label": (
            filters.period_label
        ),
        "selected_source_label": (
            filters.source_label
        ),
        "selected_risk_label": (
            filters.risk_label
        ),
        "source_analysis": (
            source_analysis
        ),

        # ----------------------------------------------------
        # PRÉDICTIONS
        # ----------------------------------------------------

        **prediction_stats,
        **risk_analysis,
        **source_stats,

        "activity_series": (
            activity
        ),

        # Compatibilité avec les templates/tests
        # de la version précédente.
        "activity_last_7_days": (
            activity
        ),

        "recent_predictions": (
            recent_predictions
        ),

        # ----------------------------------------------------
        # BATCHS
        # ----------------------------------------------------

        **batch_stats,
        "batch_prediction_analysis": (
            batch_prediction_analysis
        ),

        "recent_batches": (
            recent_batches
        ),

        # ----------------------------------------------------
        # GRAPHIQUES
        # ----------------------------------------------------

        **chart_data,
    }