from rest_framework.pagination import (
    PageNumberPagination,
)


class PredictionPagination(
    PageNumberPagination
):
    """
    Pagination utilisée pour
    l'historique des prédictions API.
    """

    page_size = 10

    page_size_query_param = (
        "page_size"
    )

    max_page_size = 50