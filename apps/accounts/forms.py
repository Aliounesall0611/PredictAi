from django.contrib.auth.forms import (
    UserChangeForm,
    UserCreationForm,
)

from .models import User


class CustomUserCreationForm(UserCreationForm):
    """
    Formulaire utilisé pour créer un utilisateur
    PredictAI depuis l'administration Django.
    """

    class Meta:
        model = User

        fields = (
            "email",
            "first_name",
            "last_name",
            "role",
        )


class CustomUserChangeForm(UserChangeForm):
    """
    Formulaire utilisé pour modifier un utilisateur
    PredictAI depuis l'administration Django.
    """

    class Meta:
        model = User

        fields = (
            "email",
            "first_name",
            "last_name",
            "role",
        )
