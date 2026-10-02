from functools import wraps

from django.contrib.auth.decorators import (
    login_required,
)
from django.core.exceptions import (
    PermissionDenied,
)


def staff_required(
    view_function,
):
    """
    Réserve l'administration ML aux utilisateurs
    Django is_staff.

    - non connecté : redirection login ;
    - connecté non staff : HTTP 403.
    """

    @login_required
    @wraps(
        view_function
    )
    def wrapper(
        request,
        *args,
        **kwargs,
    ):
        if not (
            request.user.is_active
            and request.user.is_staff
        ):
            raise PermissionDenied

        return view_function(
            request,
            *args,
            **kwargs,
        )

    return wrapper