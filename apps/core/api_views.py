from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


@extend_schema(
    tags=[
        "Documentation",
    ],
    summary=(
        "Point d'entrée de l'API PredictAI"
    ),
    description=(
        "Retourne la version de l'API et "
        "les principales ressources disponibles."
    ),
    auth=[],
    responses={
        200: OpenApiTypes.OBJECT,
    },
)
class APIRootAPIView(APIView):
    """
    GET /api/v1/
    """

    authentication_classes = []

    permission_classes = [
        AllowAny,
    ]

    def get(
        self,
        request,
    ):
        return Response(
            {
                "name": (
                    "PredictAI REST API"
                ),
                "version": "v1",
                "status": "available",
                "authentication": "Token",

                "documentation": {
                    "json": (
                        "/api/v1/docs/"
                    ),
                    "openapi": (
                        "/api/v1/schema/"
                    ),
                    "swagger": (
                        "/api/v1/swagger/"
                    ),
                    "redoc": (
                        "/api/v1/redoc/"
                    ),
                },

                "endpoints": {
                    "authentication": (
                        "/api/v1/auth/token/"
                    ),
                    "token_revoke": (
                        "/api/v1/"
                        "auth/token/revoke/"
                    ),
                    "current_user": (
                        "/api/v1/me/"
                    ),
                    "prediction": (
                        "/api/v1/predict/"
                    ),
                    "history": (
                        "/api/v1/predictions/"
                    ),
                    "statistics": (
                        "/api/v1/stats/"
                    ),
                    "model": (
                        "/api/v1/model/"
                    ),
                },
            },
            status=status.HTTP_200_OK,
        )


@extend_schema(
    tags=[
        "Documentation",
    ],
    summary=(
        "Documentation JSON légère"
    ),
    description=(
        "Documentation JSON historique "
        "de l'API PredictAI."
    ),
    auth=[],
    responses={
        200: OpenApiTypes.OBJECT,
    },
)
class APIDocumentationAPIView(
    APIView
):
    """
    GET /api/v1/docs/
    """

    authentication_classes = []

    permission_classes = [
        AllowAny,
    ]

    def get(
        self,
        request,
    ):
        documentation = {
            "api": {
                "name": (
                    "PredictAI REST API"
                ),
                "version": "v1",
                "base_url": (
                    "/api/v1/"
                ),
            },

            "interactive_documentation": {
                "swagger": (
                    "/api/v1/swagger/"
                ),
                "redoc": (
                    "/api/v1/redoc/"
                ),
                "openapi_schema": (
                    "/api/v1/schema/"
                ),
            },

            "authentication": {
                "type": "Token",

                "header": (
                    "Authorization: "
                    "Token <token>"
                ),

                "obtain_token": {
                    "method": "POST",
                    "url": (
                        "/api/v1/"
                        "auth/token/"
                    ),
                    "body": {
                        "email": (
                            "user@example.com"
                        ),
                        "password": (
                            "your-password"
                        ),
                    },
                },

                "revoke_token": {
                    "method": "POST",
                    "url": (
                        "/api/v1/"
                        "auth/token/revoke/"
                    ),
                },
            },

            "endpoints": {
                "current_user": {
                    "method": "GET",
                    "url": "/api/v1/me/",
                    "authentication": True,
                },

                "predict": {
                    "method": "POST",
                    "url": (
                        "/api/v1/predict/"
                    ),
                    "authentication": True,
                },

                "predictions": {
                    "method": "GET",
                    "url": (
                        "/api/v1/"
                        "predictions/"
                    ),
                    "authentication": True,

                    "pagination": {
                        "default_page_size": 10,
                        "maximum_page_size": 50,
                    },

                    "filters": {
                        "risk_level": [
                            "low",
                            "medium",
                            "high",
                        ],
                        "prediction": [
                            0,
                            1,
                        ],
                        "batch": [
                            True,
                            False,
                        ],
                    },
                },

                "prediction_detail": {
                    "method": "GET",
                    "url": (
                        "/api/v1/"
                        "predictions/<id>/"
                    ),
                    "authentication": True,
                },

                "statistics": {
                    "method": "GET",
                    "url": (
                        "/api/v1/stats/"
                    ),
                    "authentication": True,
                },

                "model": {
                    "method": "GET",
                    "url": (
                        "/api/v1/model/"
                    ),
                    "authentication": True,
                },
            },

            "prediction_payload": {
                "gender": "Female",
                "SeniorCitizen": "No",
                "Partner": "Yes",
                "Dependents": "No",
                "tenure": 12,
                "PhoneService": "Yes",
                "MultipleLines": "No",

                "InternetService": (
                    "Fiber optic"
                ),

                "OnlineSecurity": "No",
                "OnlineBackup": "Yes",

                "DeviceProtection": (
                    "No"
                ),

                "TechSupport": "No",
                "StreamingTV": "Yes",
                "StreamingMovies": "Yes",

                "Contract": (
                    "Month-to-month"
                ),

                "PaperlessBilling": "Yes",

                "PaymentMethod": (
                    "Electronic check"
                ),

                "MonthlyCharges": 89.50,
                "TotalCharges": 1074.00,
            },

            "error_format": {
                "success": False,

                "error": {
                    "status_code": 400,
                    "code": (
                        "validation_error"
                    ),
                    "message": (
                        "Les données envoyées "
                        "sont invalides."
                    ),
                    "details": {},
                },
            },
        }

        return Response(
            documentation,
            status=status.HTTP_200_OK,
        )