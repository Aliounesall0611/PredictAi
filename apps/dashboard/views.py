from django.contrib.auth.decorators import (
    login_required,
)
from django.shortcuts import render

from .services import (
    build_dashboard_context,
)


@login_required
def dashboard_view(request):
    """
    Tableau de bord analytique personnel.

    Les paramètres GET contrôlent les
    filtres d'analyse :

    ?period=7
    ?period=30
    ?period=90
    ?period=all

    ?source=all
    ?source=manual
    ?source=batch

    ?risk=all
    ?risk=low
    ?risk=medium
    ?risk=high
    """

    context = (
        build_dashboard_context(
            user=request.user,
            query_params=request.GET,
        )
    )

    return render(
        request,
        "dashboard/dashboard.html",
        context,
    )