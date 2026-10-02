from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import isfinite
from typing import Any, Mapping
from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import (
    Avg,
    Count,
    Q,
    QuerySet,
    TextField,
)
from django.db.models.functions import Cast
from django.utils.dateparse import parse_date

from .models import Prediction


# ============================================================
# CONSTANTES
# ============================================================


DEFAULT_PAGE_SIZE = 10

ALLOWED_PAGE_SIZES = (
    10,
    25,
    50,
    100,
)


RISK_ALL = "all"

VALID_RISKS = {
    RISK_ALL,
    Prediction.RISK_LOW,
    Prediction.RISK_MEDIUM,
    Prediction.RISK_HIGH,
}


DECISION_ALL = "all"
DECISION_CHURN = "churn"
DECISION_STAY = "stay"

VALID_DECISIONS = {
    DECISION_ALL,
    DECISION_CHURN,
    DECISION_STAY,
}


SOURCE_ALL = "all"
SOURCE_MANUAL = "manual"
SOURCE_BATCH = "batch"

VALID_SOURCES = {
    SOURCE_ALL,
    SOURCE_MANUAL,
    SOURCE_BATCH,
}


SORT_NEWEST = "newest"
SORT_OLDEST = "oldest"
SORT_PROBABILITY_DESC = "probability_desc"
SORT_PROBABILITY_ASC = "probability_asc"

VALID_SORTS = {
    SORT_NEWEST,
    SORT_OLDEST,
    SORT_PROBABILITY_DESC,
    SORT_PROBABILITY_ASC,
}


SORT_OPTIONS = (
    {
        "value": SORT_NEWEST,
        "label": "Plus récentes",
    },
    {
        "value": SORT_OLDEST,
        "label": "Plus anciennes",
    },
    {
        "value": SORT_PROBABILITY_DESC,
        "label": (
            "Probabilité de churn décroissante"
        ),
    },
    {
        "value": SORT_PROBABILITY_ASC,
        "label": (
            "Probabilité de churn croissante"
        ),
    },
)


# ============================================================
# FILTRES
# ============================================================


@dataclass(
    frozen=True
)
class HistoryFilters:
    """
    Représente les critères actifs
    dans l'historique avancé.
    """

    q: str = ""

    risk: str = RISK_ALL

    decision: str = (
        DECISION_ALL
    )

    source: str = SOURCE_ALL

    date_from: date | None = None

    date_to: date | None = None

    min_probability: (
        float
        | None
    ) = None

    max_probability: (
        float
        | None
    ) = None

    model_version: str = ""

    sort: str = SORT_NEWEST

    page_size: int = (
        DEFAULT_PAGE_SIZE
    )

    @property
    def has_active_filters(
        self,
    ) -> bool:
        """
        Le tri et la taille de page ne sont
        pas considérés comme des filtres métier.
        """

        return any(
            [
                bool(
                    self.q
                ),
                self.risk
                != RISK_ALL,
                self.decision
                != DECISION_ALL,
                self.source
                != SOURCE_ALL,
                self.date_from
                is not None,
                self.date_to
                is not None,
                self.min_probability
                is not None,
                self.max_probability
                is not None,
                bool(
                    self.model_version
                ),
            ]
        )

    @property
    def active_filter_count(
        self,
    ) -> int:
        values = [
            bool(
                self.q
            ),
            self.risk
            != RISK_ALL,
            self.decision
            != DECISION_ALL,
            self.source
            != SOURCE_ALL,
            self.date_from
            is not None,
            self.date_to
            is not None,
            (
                self.min_probability
                is not None
            ),
            (
                self.max_probability
                is not None
            ),
            bool(
                self.model_version
            ),
        ]

        return sum(
            1
            for value
            in values
            if value
        )

    @property
    def date_from_value(
        self,
    ) -> str:
        if self.date_from is None:
            return ""

        return (
            self.date_from
            .isoformat()
        )

    @property
    def date_to_value(
        self,
    ) -> str:
        if self.date_to is None:
            return ""

        return (
            self.date_to
            .isoformat()
        )

    @property
    def min_probability_value(
        self,
    ) -> str:
        if (
            self.min_probability
            is None
        ):
            return ""

        return str(
            self.min_probability
        )

    @property
    def max_probability_value(
        self,
    ) -> str:
        if (
            self.max_probability
            is None
        ):
            return ""

        return str(
            self.max_probability
        )


# ============================================================
# UTILITAIRES
# ============================================================


def calculate_percentage(
    part: int | float,
    total: int | float,
) -> float:
    """
    Calcule un pourcentage sûr.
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


def _clean_text(
    value: Any,
    *,
    max_length: int,
) -> str:
    """
    Nettoyage léger d'un paramètre GET.
    """

    text = str(
        value
        or ""
    ).strip()

    return text[
        :max_length
    ]


def _clean_enum(
    value: Any,
    *,
    valid_values: set[str],
    default: str,
) -> str:
    cleaned = (
        _clean_text(
            value,
            max_length=50,
        )
        .lower()
    )

    if (
        cleaned
        not in valid_values
    ):
        return default

    return cleaned


def _parse_date_value(
    value: Any,
) -> date | None:
    cleaned = _clean_text(
        value,
        max_length=10,
    )

    if not cleaned:
        return None

    try:
        return parse_date(
            cleaned
        )

    except ValueError:
        return None


def _parse_percentage(
    value: Any,
) -> float | None:
    """
    Accepte une valeur entre 0 et 100.

    Les virgules décimales sont également
    acceptées.
    """

    cleaned = (
        _clean_text(
            value,
            max_length=20,
        )
        .replace(
            ",",
            ".",
        )
    )

    if not cleaned:
        return None

    try:
        number = float(
            cleaned
        )

    except (
        TypeError,
        ValueError,
    ):
        return None

    if not isfinite(
        number
    ):
        return None

    if not (
        0.0
        <= number
        <= 100.0
    ):
        return None

    return round(
        number,
        2,
    )


def _parse_page_size(
    value: Any,
) -> int:
    try:
        page_size = int(
            value
        )

    except (
        TypeError,
        ValueError,
    ):
        return (
            DEFAULT_PAGE_SIZE
        )

    if (
        page_size
        not in ALLOWED_PAGE_SIZES
    ):
        return (
            DEFAULT_PAGE_SIZE
        )

    return page_size


# ============================================================
# PARSING DES PARAMÈTRES GET
# ============================================================


def parse_history_filters(
    query_params: (
        Mapping[str, Any]
        | None
    ),
) -> HistoryFilters:
    """
    Transforme request.GET en critères
    validés.

    Une valeur incorrecte ne casse jamais
    la page : elle retombe sur une valeur
    sûre.
    """

    if query_params is None:
        query_params = {}

    q = _clean_text(
        query_params.get(
            "q",
            "",
        ),
        max_length=100,
    )

    risk = _clean_enum(
        query_params.get(
            "risk",
            RISK_ALL,
        ),
        valid_values=(
            VALID_RISKS
        ),
        default=RISK_ALL,
    )

    decision = _clean_enum(
        query_params.get(
            "decision",
            DECISION_ALL,
        ),
        valid_values=(
            VALID_DECISIONS
        ),
        default=(
            DECISION_ALL
        ),
    )

    source = _clean_enum(
        query_params.get(
            "source",
            SOURCE_ALL,
        ),
        valid_values=(
            VALID_SOURCES
        ),
        default=SOURCE_ALL,
    )

    date_from = (
        _parse_date_value(
            query_params.get(
                "date_from"
            )
        )
    )

    date_to = (
        _parse_date_value(
            query_params.get(
                "date_to"
            )
        )
    )

    if (
        date_from
        and date_to
        and date_from
        > date_to
    ):
        (
            date_from,
            date_to,
        ) = (
            date_to,
            date_from,
        )

    min_probability = (
        _parse_percentage(
            query_params.get(
                "min_probability"
            )
        )
    )

    max_probability = (
        _parse_percentage(
            query_params.get(
                "max_probability"
            )
        )
    )

    if (
        min_probability
        is not None
        and max_probability
        is not None
        and min_probability
        > max_probability
    ):
        (
            min_probability,
            max_probability,
        ) = (
            max_probability,
            min_probability,
        )

    model_version = (
        _clean_text(
            query_params.get(
                "model_version",
                "",
            ),
            max_length=50,
        )
    )

    sort = _clean_enum(
        query_params.get(
            "sort",
            SORT_NEWEST,
        ),
        valid_values=(
            VALID_SORTS
        ),
        default=(
            SORT_NEWEST
        ),
    )

    page_size = (
        _parse_page_size(
            query_params.get(
                "page_size",
                DEFAULT_PAGE_SIZE,
            )
        )
    )

    return HistoryFilters(
        q=q,
        risk=risk,
        decision=decision,
        source=source,
        date_from=date_from,
        date_to=date_to,
        min_probability=(
            min_probability
        ),
        max_probability=(
            max_probability
        ),
        model_version=(
            model_version
        ),
        sort=sort,
        page_size=page_size,
    )


# ============================================================
# QUERYSET UTILISATEUR
# ============================================================


def get_user_history_queryset(
    *,
    user,
) -> QuerySet:
    """
    Frontière de sécurité principale.

    Aucune prédiction appartenant à un
    autre utilisateur ne doit entrer
    dans l'historique.
    """

    return (
        Prediction.objects
        .filter(
            user=user
        )
        .select_related(
            "batch"
        )
    )


# ============================================================
# APPLICATION DES FILTRES
# ============================================================


def apply_history_filters(
    *,
    queryset: QuerySet,
    filters: HistoryFilters,
) -> QuerySet:
    """
    Applique recherche, filtres et tri.
    """

    # --------------------------------------------------------
    # RECHERCHE
    # --------------------------------------------------------

    if filters.q:
        query = filters.q

        queryset = (
            queryset.annotate(
                history_input_text=Cast(
                    "input_data",
                    output_field=(
                        TextField()
                    ),
                )
            )
        )

        search_query = (
            Q(
                model_name__icontains=(
                    query
                )
            )
            |
            Q(
                model_version__icontains=(
                    query
                )
            )
            |
            Q(
                prediction_label__icontains=(
                    query
                )
            )
            |
            Q(
                batch__original_filename__icontains=(
                    query
                )
            )
            |
            Q(
                history_input_text__icontains=(
                    query
                )
            )
        )

        if query.isdigit():
            identifier = int(
                query
            )

            search_query = (
                search_query
                |
                Q(
                    pk=identifier
                )
                |
                Q(
                    batch_id=identifier
                )
            )

        queryset = (
            queryset.filter(
                search_query
            )
        )

    # --------------------------------------------------------
    # RISQUE
    # --------------------------------------------------------

    if (
        filters.risk
        != RISK_ALL
    ):
        queryset = (
            queryset.filter(
                risk_level=(
                    filters.risk
                )
            )
        )

    # --------------------------------------------------------
    # DÉCISION
    # --------------------------------------------------------

    if (
        filters.decision
        == DECISION_CHURN
    ):
        queryset = (
            queryset.filter(
                prediction=(
                    Prediction
                    .PREDICTION_CHURN
                )
            )
        )

    elif (
        filters.decision
        == DECISION_STAY
    ):
        queryset = (
            queryset.filter(
                prediction=(
                    Prediction
                    .PREDICTION_NO_CHURN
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
    # DATES
    # --------------------------------------------------------

    if (
        filters.date_from
        is not None
    ):
        queryset = (
            queryset.filter(
                created_at__date__gte=(
                    filters.date_from
                )
            )
        )

    if (
        filters.date_to
        is not None
    ):
        queryset = (
            queryset.filter(
                created_at__date__lte=(
                    filters.date_to
                )
            )
        )

    # --------------------------------------------------------
    # PROBABILITÉ
    # --------------------------------------------------------

    if (
        filters.min_probability
        is not None
    ):
        queryset = (
            queryset.filter(
                churn_probability__gte=(
                    filters.min_probability
                    / 100
                )
            )
        )

    if (
        filters.max_probability
        is not None
    ):
        queryset = (
            queryset.filter(
                churn_probability__lte=(
                    filters.max_probability
                    / 100
                )
            )
        )

    # --------------------------------------------------------
    # VERSION DU MODÈLE
    # --------------------------------------------------------

    if filters.model_version:
        queryset = (
            queryset.filter(
                model_version=(
                    filters.model_version
                )
            )
        )

    # --------------------------------------------------------
    # TRI
    # --------------------------------------------------------

    ordering = {
        SORT_NEWEST: (
            "-created_at",
            "-id",
        ),
        SORT_OLDEST: (
            "created_at",
            "id",
        ),
        SORT_PROBABILITY_DESC: (
            "-churn_probability",
            "-created_at",
            "-id",
        ),
        SORT_PROBABILITY_ASC: (
            "churn_probability",
            "created_at",
            "id",
        ),
    }

    return queryset.order_by(
        *ordering[
            filters.sort
        ]
    )


# ============================================================
# QUERYSET COMPLET FILTRÉ
# ============================================================


def get_filtered_history_queryset(
    *,
    user,
    query_params: (
        Mapping[str, Any]
        | None
    ),
) -> tuple[
    QuerySet,
    QuerySet,
    HistoryFilters,
]:
    """
    Retourne :
    - QuerySet utilisateur complet ;
    - QuerySet filtré ;
    - filtres normalisés.
    """

    base_queryset = (
        get_user_history_queryset(
            user=user
        )
    )

    filters = (
        parse_history_filters(
            query_params
        )
    )

    filtered_queryset = (
        apply_history_filters(
            queryset=(
                base_queryset
            ),
            filters=filters,
        )
    )

    return (
        base_queryset,
        filtered_queryset,
        filters,
    )


# ============================================================
# STATISTIQUES
# ============================================================


def get_history_statistics(
    *,
    queryset: QuerySet,
) -> dict[str, Any]:
    """
    Statistiques calculées sur le résultat
    filtré, avant pagination.
    """

    raw = queryset.aggregate(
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

        manual_count=Count(
            "id",
            filter=Q(
                batch__isnull=True
            ),
        ),

        batch_count=Count(
            "id",
            filter=Q(
                batch__isnull=False
            ),
        ),
    )

    total = (
        raw[
            "total_count"
        ]
        or 0
    )

    churn_count = (
        raw[
            "churn_count"
        ]
        or 0
    )

    no_churn_count = (
        raw[
            "no_churn_count"
        ]
        or 0
    )

    low_risk_count = (
        raw[
            "low_risk_count"
        ]
        or 0
    )

    medium_risk_count = (
        raw[
            "medium_risk_count"
        ]
        or 0
    )

    high_risk_count = (
        raw[
            "high_risk_count"
        ]
        or 0
    )

    manual_count = (
        raw[
            "manual_count"
        ]
        or 0
    )

    batch_count = (
        raw[
            "batch_count"
        ]
        or 0
    )

    average_probability = float(
        raw[
            "average_probability"
        ]
        or 0
    )

    return {
        "total": total,

        "churn_count": (
            churn_count
        ),

        "no_churn_count": (
            no_churn_count
        ),

        "churn_rate": (
            calculate_percentage(
                churn_count,
                total,
            )
        ),

        "no_churn_rate": (
            calculate_percentage(
                no_churn_count,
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
                total,
            )
        ),

        "medium_risk_percent": (
            calculate_percentage(
                medium_risk_count,
                total,
            )
        ),

        "high_risk_percent": (
            calculate_percentage(
                high_risk_count,
                total,
            )
        ),

        "manual_count": (
            manual_count
        ),

        "batch_count": (
            batch_count
        ),

        "manual_percent": (
            calculate_percentage(
                manual_count,
                total,
            )
        ),

        "batch_percent": (
            calculate_percentage(
                batch_count,
                total,
            )
        ),
    }


# ============================================================
# VERSIONS DE MODÈLE DISPONIBLES
# ============================================================


def get_available_model_versions(
    *,
    queryset: QuerySet,
) -> list[str]:
    """
    Sert à remplir le select de version.
    """

    versions = (
        queryset.exclude(
            model_version=""
        )
        .order_by(
            "model_version"
        )
        .values_list(
            "model_version",
            flat=True,
        )
        .distinct()
    )

    return list(
        versions
    )


# ============================================================
# QUERY STRING
# ============================================================


def build_query_string(
    query_params: (
        Mapping[str, Any]
        | None
    ),
    *,
    exclude: set[str] | None = None,
) -> str:
    """
    Reconstruit les paramètres GET afin de
    conserver les filtres dans pagination
    et exports.
    """

    if query_params is None:
        return ""

    excluded = (
        exclude
        or set()
    )

    pairs: list[
        tuple[str, str]
    ] = []

    if hasattr(
        query_params,
        "lists",
    ):
        for (
            key,
            values,
        ) in query_params.lists():
            if key in excluded:
                continue

            for value in values:
                if (
                    value
                    is None
                    or str(
                        value
                    )
                    == ""
                ):
                    continue

                pairs.append(
                    (
                        key,
                        str(
                            value
                        ),
                    )
                )

    else:
        for (
            key,
            value,
        ) in query_params.items():
            if key in excluded:
                continue

            if (
                value
                is None
                or str(
                    value
                )
                == ""
            ):
                continue

            if isinstance(
                value,
                (
                    list,
                    tuple,
                ),
            ):
                for item in value:
                    pairs.append(
                        (
                            key,
                            str(
                                item
                            ),
                        )
                    )

            else:
                pairs.append(
                    (
                        key,
                        str(
                            value
                        ),
                    )
                )

    return urlencode(
        pairs
    )


# ============================================================
# CONTEXTE DE LA PAGE
# ============================================================


def build_history_context(
    *,
    user,
    query_params: (
        Mapping[str, Any]
        | None
    ),
) -> dict[str, Any]:
    """
    Construit tout le contexte de
    templates/predictions/history.html.
    """

    (
        base_queryset,
        filtered_queryset,
        filters,
    ) = (
        get_filtered_history_queryset(
            user=user,
            query_params=query_params,
        )
    )

    statistics = (
        get_history_statistics(
            queryset=(
                filtered_queryset
            )
        )
    )

    paginator = Paginator(
        filtered_queryset,
        filters.page_size,
    )

    page_number = None

    if query_params is not None:
        page_number = (
            query_params.get(
                "page"
            )
        )

    page_obj = (
        paginator.get_page(
            page_number
        )
    )

    raw_pages = (
        paginator
        .get_elided_page_range(
            number=(
                page_obj.number
            ),
            on_each_side=2,
            on_ends=1,
        )
    )

    pagination_pages = []

    for item in raw_pages:
        if (
            str(
                item
            )
            == str(
                Paginator.ELLIPSIS
            )
        ):
            pagination_pages.append(
                None
            )

        else:
            pagination_pages.append(
                item
            )

    filters_query = (
        build_query_string(
            query_params,
            exclude={
                "page",
                "export",
            },
        )
    )

    filters_query_prefix = (
        (
            f"{filters_query}&"
        )
        if filters_query
        else ""
    )

    all_predictions_count = (
        base_queryset.count()
    )

    return {
        # Compatibilité avec l'ancien template.
        "page_obj": (
            page_obj
        ),

        "predictions": (
            page_obj.object_list
        ),

        # Filtres.
        "history_filters": (
            filters
        ),

        "filters_active": (
            filters.has_active_filters
        ),

        "active_filter_count": (
            filters.active_filter_count
        ),

        # Statistiques.
        "history_stats": (
            statistics
        ),

        "filtered_count": (
            statistics[
                "total"
            ]
        ),

        "all_predictions_count": (
            all_predictions_count
        ),

        # Sélecteurs.
        "sort_options": (
            SORT_OPTIONS
        ),

        "page_size_options": (
            ALLOWED_PAGE_SIZES
        ),

        "model_versions": (
            get_available_model_versions(
                queryset=(
                    base_queryset
                )
            )
        ),

        # Pagination.
        "pagination_pages": (
            pagination_pages
        ),

        "filters_query": (
            filters_query
        ),

        "filters_query_prefix": (
            filters_query_prefix
        ),

        "result_start_index": (
            page_obj.start_index()
        ),

        "result_end_index": (
            page_obj.end_index()
        ),
    }