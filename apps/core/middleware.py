from django.utils.cache import patch_cache_control


class PrivateNoCacheMiddleware:
    """
    Empêche le navigateur de conserver en cache
    les pages rendues pour un utilisateur connecté.

    Cela évite notamment qu'un ancien dashboard
    contenant des données privées reste accessible
    visuellement après une déconnexion.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        user = getattr(
            request,
            "user",
            None,
        )

        if (
            user is not None
            and user.is_authenticated
        ):
            patch_cache_control(
                response,
                private=True,
                no_cache=True,
                no_store=True,
                must_revalidate=True,
                max_age=0,
            )

        return response