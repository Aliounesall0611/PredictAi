from django.shortcuts import render


def home(request):
    """
    Affiche la page d'accueil publique de PredictAI.
    """

    context = {
        "page_title": "PredictAI — Anticiper le churn client",
    }

    return render(
        request,
        "core/home.html",
        context,
    )
