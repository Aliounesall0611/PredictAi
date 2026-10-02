from rest_framework import status
from rest_framework.authtoken.models import (
    Token,
)
from rest_framework.permissions import (
    AllowAny,
    IsAuthenticated,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from .api_serializers import (
    CurrentUserSerializer,
    TokenLoginSerializer,
)

from drf_spectacular.types import (
    OpenApiTypes,
)
from drf_spectacular.utils import (
    extend_schema,
)


@extend_schema(
    tags=[
        "Authentification"
    ],
    summary=(
        "Obtenir un token API"
    ),
    description=(
        "Authentifie un utilisateur "
        "avec son adresse e-mail et "
        "son mot de passe puis retourne "
        "un token PredictAI."
    ),
    request=TokenLoginSerializer,
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
    },
)

# ============================================================
# CRÉATION TOKEN
# ============================================================


class TokenCreateAPIView(APIView):
    """
    POST /api/v1/auth/token/
    """

    authentication_classes = []

    permission_classes = [
        AllowAny,
    ]

    def post(
        self,
        request,
    ):
        serializer = (
            TokenLoginSerializer(
                data=request.data,
                context={
                    "request": request,
                },
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        user = serializer.validated_data[
            "user"
        ]

        token, _ = (
            Token.objects.get_or_create(
                user=user
            )
        )

        return Response(
            {
                "token": token.key,
                "token_type": "Token",
                "user": {
                    "id": user.pk,
                    "email": user.email,
                    "first_name": (
                        user.first_name
                    ),
                    "last_name": (
                        user.last_name
                    ),
                    "role": user.role,
                },
            },
            status=status.HTTP_200_OK,
        )



@extend_schema(
    tags=[
        "Authentification"
    ],
    summary=(
        "Révoquer le token API"
    ),
    request=None,
    responses={
        204: None,
        401: OpenApiTypes.OBJECT,
    },
)

# ============================================================
# RÉVOCATION TOKEN
# ============================================================


class TokenRevokeAPIView(APIView):
    """
    POST /api/v1/auth/token/revoke/
    """

    permission_classes = [
        IsAuthenticated,
    ]

    def post(
        self,
        request,
    ):
        Token.objects.filter(
            user=request.user
        ).delete()

        return Response(
            status=(
                status.HTTP_204_NO_CONTENT
            ),
        )


@extend_schema(
    tags=[
        "Compte"
    ],
    summary=(
        "Utilisateur actuellement connecté"
    ),
    request=None,
    responses={
        200: CurrentUserSerializer,
        401: OpenApiTypes.OBJECT,
    },
)

# ============================================================
# UTILISATEUR COURANT
# ============================================================


class CurrentUserAPIView(APIView):
    """
    GET /api/v1/me/

    Retourne uniquement les informations
    de l'utilisateur correspondant au token.
    """

    permission_classes = [
        IsAuthenticated,
    ]

    def get(
        self,
        request,
    ):
        serializer = (
            CurrentUserSerializer(
                request.user
            )
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )