from django.contrib.auth import authenticate
from rest_framework import serializers

from .models import User


# ============================================================
# AUTHENTIFICATION TOKEN
# ============================================================


class TokenLoginSerializer(
    serializers.Serializer
):
    """
    Valide les identifiants utilisés
    pour obtenir un token API.
    """

    email = serializers.EmailField(
        write_only=True,
    )

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={
            "input_type": "password",
        },
    )

    def validate(self, attrs):
        email = (
            attrs["email"]
            .strip()
            .lower()
        )

        password = attrs[
            "password"
        ]

        request = self.context.get(
            "request"
        )

        user = authenticate(
            request=request,
            username=email,
            password=password,
        )

        if user is None:
            raise serializers.ValidationError(
                {
                    "detail": (
                        "Adresse e-mail ou mot "
                        "de passe incorrect."
                    ),
                }
            )

        if not user.is_active:
            raise serializers.ValidationError(
                {
                    "detail": (
                        "Adresse e-mail ou mot "
                        "de passe incorrect."
                    ),
                }
            )

        attrs[
            "user"
        ] = user

        return attrs


# ============================================================
# UTILISATEUR COURANT
# ============================================================


class CurrentUserSerializer(
    serializers.ModelSerializer
):
    """
    Informations publiques du compte
    actuellement authentifié.

    Aucun champ sensible n'est exposé.
    """

    role_label = serializers.CharField(
        source="get_role_display",
        read_only=True,
    )

    class Meta:
        model = User

        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "role",
            "role_label",
            "created_at",
        )

        read_only_fields = fields