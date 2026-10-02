from django.core.exceptions import (
    PermissionDenied as DjangoPermissionDenied,
)
from django.http import Http404
from rest_framework.exceptions import (
    AuthenticationFailed,
    MethodNotAllowed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.views import exception_handler


def predictai_exception_handler(
    exc,
    context,
):
    """
    Formate les erreurs Django REST Framework
    avec une structure JSON commune.

    Certaines vues Django/DRF peuvent lever
    directement Http404 ou PermissionDenied
    de Django. Ils sont également pris en
    charge ici.
    """

    response = exception_handler(
        exc,
        context,
    )

    # Si DRF ne sait pas traiter l'exception,
    # on laisse Django gérer l'erreur.
    if response is None:
        return response

    original_data = response.data

    # ======================================================
    # ERREURS DE VALIDATION
    # ======================================================

    if isinstance(
        exc,
        ValidationError,
    ):
        code = "validation_error"

        message = (
            "Les données envoyées "
            "sont invalides."
        )

    # ======================================================
    # AUTHENTIFICATION ABSENTE
    # ======================================================

    elif isinstance(
        exc,
        NotAuthenticated,
    ):
        code = "authentication_required"

        message = (
            "Une authentification "
            "est nécessaire."
        )

    # ======================================================
    # AUTHENTIFICATION INVALIDE
    # ======================================================

    elif isinstance(
        exc,
        AuthenticationFailed,
    ):
        code = "authentication_failed"

        message = (
            "Les informations "
            "d'authentification sont invalides."
        )

    # ======================================================
    # PERMISSION REFUSÉE
    # ======================================================

    elif isinstance(
        exc,
        (
            PermissionDenied,
            DjangoPermissionDenied,
        ),
    ):
        code = "permission_denied"

        message = (
            "Vous n'êtes pas autorisé "
            "à effectuer cette action."
        )

    # ======================================================
    # RESSOURCE INTROUVABLE
    # ======================================================
    #
    # RetrieveAPIView peut lever directement
    # django.http.Http404.
    #
    # DRF sait le transformer en réponse 404,
    # mais notre handler reçoit toujours
    # l'exception Http404 d'origine.
    # ======================================================

    elif isinstance(
        exc,
        (
            NotFound,
            Http404,
        ),
    ):
        code = "not_found"

        message = (
            "La ressource demandée "
            "est introuvable."
        )

    # ======================================================
    # MÉTHODE HTTP INTERDITE
    # ======================================================

    elif isinstance(
        exc,
        MethodNotAllowed,
    ):
        code = "method_not_allowed"

        message = (
            "Cette méthode HTTP "
            "n'est pas autorisée."
        )

    # ======================================================
    # AUTRE ERREUR API GÉRÉE PAR DRF
    # ======================================================

    else:
        code = "api_error"

        message = (
            "Une erreur est survenue "
            "pendant le traitement "
            "de la requête."
        )

    # ======================================================
    # FORMAT STANDARD PREDICTAI
    # ======================================================

    response.data = {
        "success": False,
        "error": {
            "status_code": (
                response.status_code
            ),
            "code": code,
            "message": message,
            "details": original_data,
        },
    }

    return response