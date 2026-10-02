import logging


from django.db.models import (
    Avg,
    Count,
    Max,
    Q,
    Sum,
)
from rest_framework import status
from rest_framework.exceptions import (
    ValidationError,
)
from rest_framework.generics import (
    ListAPIView,
    RetrieveAPIView,
)
from rest_framework.permissions import (
    IsAuthenticated,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ml_engine.exceptions import (
    InvalidPredictionInputError,
    MLEngineError,
)
from apps.ml_engine.services import (
    get_model_info,
    predict_churn,
)

from .explanation_services import (
    build_prediction_explanation_snapshot,
)

from .api_pagination import (
    PredictionPagination,
)
from .api_serializers import (
    ChurnPredictionInputSerializer,
    PredictionDetailSerializer,
    PredictionListSerializer,
    PredictionResultSerializer,
)
from .models import (
    Prediction,
    PredictionBatch,
)

from drf_spectacular.types import (
    OpenApiTypes,
)
from drf_spectacular.utils import (
    OpenApiParameter,
    extend_schema,
)


logger = logging.getLogger(
    __name__
)


# ============================================================
# RÉPONSE D'ERREUR STANDARDISÉE
# ============================================================


def api_error_response(
    *,
    status_code,
    code,
    message,
    details=None,
):
    """
    Construit une erreur API PredictAI
    dans le format standard.
    """

    return Response(
        {
            "success": False,
            "error": {
                "status_code": (
                    status_code
                ),
                "code": code,
                "message": message,
                "details": (
                    details
                    if details is not None
                    else {}
                ),
            },
        },
        status=status_code,
    )


# ============================================================
# OUTILS
# ============================================================


def calculate_percentage(
    part,
    total,
):
    """
    Retourne un pourcentage arrondi
    à deux décimales.
    """

    if not total:
        return 0.0

    return round(
        (part / total) * 100,
        2,
    )


def get_api_risk_level(
    probability,
):
    """
    Retourne le niveau de risque
    utilisé pour l'affichage.

    Le seuil réel de décision du modèle
    reste celui enregistré dans le
    bundle Machine Learning.
    """

    if probability < 0.30:
        return Prediction.RISK_LOW

    if probability < 0.60:
        return Prediction.RISK_MEDIUM

    return Prediction.RISK_HIGH


# ============================================================
# CRÉATION D'UNE PRÉDICTION
# ============================================================

@extend_schema(
    tags=[
        "Prédictions"
    ],
    summary=(
        "Prédire le churn d'un client"
    ),
    description=(
        "Exécute le modèle Machine Learning "
        "PredictAI et sauvegarde la prédiction "
        "pour l'utilisateur authentifié."
    ),
    request=(
        ChurnPredictionInputSerializer
    ),
    responses={
        201: PredictionResultSerializer,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        503: OpenApiTypes.OBJECT,
    },
)
class PredictionAPIView(APIView):
    """
    POST /api/v1/predict/

    Reçoit les informations d'un client,
    exécute le modèle ML, calcule son
    explication SHAP puis sauvegarde la
    prédiction pour l'utilisateur authentifié.

    Le contrat JSON public de l'API reste
    inchangé.
    """

    permission_classes = [
        IsAuthenticated,
    ]

    def post(
        self,
        request,
    ):
        # --------------------------------------------------
        # VALIDATION DES DONNÉES
        # --------------------------------------------------

        serializer = (
            ChurnPredictionInputSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        customer_data = dict(
            serializer.validated_data
        )

        # --------------------------------------------------
        # NORMALISATION DES MONTANTS
        # --------------------------------------------------
        #
        # DecimalField produit des Decimal.
        #
        # Le moteur ML, SHAP et JSONField utilisent
        # ici des float, comme dans l'interface Web.
        # --------------------------------------------------

        customer_data[
            "MonthlyCharges"
        ] = float(
            customer_data[
                "MonthlyCharges"
            ]
        )

        customer_data[
            "TotalCharges"
        ] = float(
            customer_data[
                "TotalCharges"
            ]
        )

        # --------------------------------------------------
        # PRÉDICTION + EXPLICATION SHAP
        # --------------------------------------------------
        #
        # Comme pour /predict/ et les Batchs :
        #
        # 1. le modèle calcule la prédiction ;
        # 2. SHAP explique exactement cette prédiction ;
        # 3. le même snapshot est sauvegardé.
        #
        # Aucun recalcul SHAP n'est nécessaire ensuite
        # lors de la consultation de l'historique.
        # --------------------------------------------------

        try:
            prediction_result = (
                predict_churn(
                    customer_data
                )
            )

            explanation = (
                build_prediction_explanation_snapshot(
                    customer_data=(
                        customer_data
                    ),
                    prediction_result=(
                        prediction_result
                    ),
                )
            )

        except InvalidPredictionInputError as exc:
            return api_error_response(
                status_code=(
                    status.HTTP_400_BAD_REQUEST
                ),
                code=(
                    "invalid_prediction_input"
                ),
                message=(
                    "Les données de prédiction "
                    "sont invalides."
                ),
                details={
                    "reason": str(exc),
                },
            )

        except MLEngineError:
            logger.exception(
                "Erreur du moteur ML ou SHAP "
                "pendant une prédiction via "
                "l'API."
            )

            # On conserve volontairement le contrat
            # public déjà existant de l'API.
            return api_error_response(
                status_code=(
                    status
                    .HTTP_503_SERVICE_UNAVAILABLE
                ),
                code=(
                    "ml_engine_unavailable"
                ),
                message=(
                    "Le moteur de prédiction "
                    "est temporairement "
                    "indisponible."
                ),
            )

        except Exception:
            logger.exception(
                "Erreur inattendue pendant "
                "une prédiction via l'API."
            )

            return api_error_response(
                status_code=(
                    status
                    .HTTP_500_INTERNAL_SERVER_ERROR
                ),
                code="internal_error",
                message=(
                    "Une erreur interne est "
                    "survenue pendant la "
                    "prédiction."
                ),
            )

        # --------------------------------------------------
        # NIVEAU DE RISQUE
        # --------------------------------------------------

        risk_level = get_api_risk_level(
            prediction_result[
                "churn_probability"
            ]
        )

        # --------------------------------------------------
        # SAUVEGARDE EN BASE
        # --------------------------------------------------

        prediction = (
            Prediction.objects.create(
                user=request.user,
                batch=None,
                input_data=(
                    customer_data
                ),
                explanation=(
                    explanation
                ),
                prediction=(
                    prediction_result[
                        "prediction"
                    ]
                ),
                prediction_label=(
                    prediction_result[
                        "prediction_label"
                    ]
                ),
                churn_probability=(
                    prediction_result[
                        "churn_probability"
                    ]
                ),
                risk_level=(
                    risk_level
                ),
                threshold=(
                    prediction_result[
                        "threshold"
                    ]
                ),
                model_name=(
                    prediction_result[
                        "model_name"
                    ]
                ),
                model_version=(
                    prediction_result[
                        "model_version"
                    ]
                ),
            )
        )

        # --------------------------------------------------
        # RÉPONSE API
        # --------------------------------------------------
        #
        # Aucun changement du serializer public :
        # la Phase 9.9.1 garantit la persistance SHAP,
        # sans imposer de modification du contrat REST.
        # --------------------------------------------------

        output_serializer = (
            PredictionResultSerializer(
                prediction
            )
        )

        return Response(
            output_serializer.data,
            status=(
                status.HTTP_201_CREATED
            ),
        )

# ============================================================
# HISTORIQUE DES PRÉDICTIONS
# ============================================================

@extend_schema(
    tags=[
        "Prédictions"
    ],
    summary=(
        "Historique des prédictions"
    ),
    parameters=[
        OpenApiParameter(
            name="risk_level",
            type=str,
            enum=[
                "low",
                "medium",
                "high",
            ],
            required=False,
        ),

        OpenApiParameter(
            name="prediction",
            type=int,
            enum=[
                0,
                1,
            ],
            required=False,
        ),

        OpenApiParameter(
            name="batch",
            type=bool,
            required=False,
        ),

        OpenApiParameter(
            name="page",
            type=int,
            required=False,
        ),

        OpenApiParameter(
            name="page_size",
            type=int,
            required=False,
        ),
    ],
)
class PredictionListAPIView(
    ListAPIView
):
    """
    GET /api/v1/predictions/

    Retourne uniquement les prédictions
    appartenant à l'utilisateur connecté.

    Filtres disponibles :

    ?risk_level=low
    ?risk_level=medium
    ?risk_level=high

    ?prediction=0
    ?prediction=1

    ?batch=true
    ?batch=false
    """

    serializer_class = (
        PredictionListSerializer
    )

    permission_classes = [
        IsAuthenticated,
    ]

    pagination_class = (
        PredictionPagination
    )

    def get_queryset(self):
        # --------------------------------------------------
        # SÉCURITÉ UTILISATEUR
        # --------------------------------------------------

        queryset = (
            Prediction.objects
            .filter(
                user=self.request.user
            )
            .select_related(
                "batch"
            )
            .order_by(
                "-created_at"
            )
        )

        # --------------------------------------------------
        # FILTRE PAR NIVEAU DE RISQUE
        # --------------------------------------------------

        risk_level = (
            self.request
            .query_params
            .get(
                "risk_level"
            )
        )

        if risk_level:
            valid_risks = {
                Prediction.RISK_LOW,
                Prediction.RISK_MEDIUM,
                Prediction.RISK_HIGH,
            }

            if risk_level not in valid_risks:
                raise ValidationError(
                    {
                        "risk_level": (
                            "Valeur invalide. "
                            "Utilisez low, medium "
                            "ou high."
                        ),
                    }
                )

            queryset = queryset.filter(
                risk_level=risk_level
            )

        # --------------------------------------------------
        # FILTRE PAR DÉCISION
        # --------------------------------------------------

        prediction = (
            self.request
            .query_params
            .get(
                "prediction"
            )
        )

        if prediction is not None:
            if prediction not in {
                "0",
                "1",
            }:
                raise ValidationError(
                    {
                        "prediction": (
                            "Valeur invalide. "
                            "Utilisez 0 ou 1."
                        ),
                    }
                )

            queryset = queryset.filter(
                prediction=int(
                    prediction
                )
            )

        # --------------------------------------------------
        # FILTRE BATCH / NON-BATCH
        # --------------------------------------------------

        batch = (
            self.request
            .query_params
            .get(
                "batch"
            )
        )

        if batch is not None:
            normalized_batch = (
                batch.lower()
            )

            if normalized_batch not in {
                "true",
                "false",
            }:
                raise ValidationError(
                    {
                        "batch": (
                            "Valeur invalide. "
                            "Utilisez true ou false."
                        ),
                    }
                )

            if normalized_batch == "true":
                queryset = queryset.filter(
                    batch__isnull=False
                )

            else:
                queryset = queryset.filter(
                    batch__isnull=True
                )

        return queryset


# ============================================================
# DÉTAIL D'UNE PRÉDICTION
# ============================================================

@extend_schema(
    tags=[
        "Prédictions"
    ],
    summary=(
        "Détail d'une prédiction"
    ),
)
class PredictionDetailAPIView(
    RetrieveAPIView
):
    """
    GET /api/v1/predictions/<id>/

    Un utilisateur ne peut récupérer
    que ses propres prédictions.
    """

    serializer_class = (
        PredictionDetailSerializer
    )

    permission_classes = [
        IsAuthenticated,
    ]

    lookup_field = "pk"

    def get_queryset(self):
        return (
            Prediction.objects
            .filter(
                user=self.request.user
            )
            .select_related(
                "batch"
            )
        )


# ============================================================
# STATISTIQUES PERSONNELLES
# ============================================================

@extend_schema(
    tags=[
        "Prédictions"
    ],
    summary=(
        "Statistiques de l'utilisateur"
    ),
    responses={
        200: OpenApiTypes.OBJECT,
    },
)
class PredictionStatsAPIView(APIView):
    """
    GET /api/v1/stats/

    Retourne les statistiques PredictAI
    de l'utilisateur authentifié.
    """

    permission_classes = [
        IsAuthenticated,
    ]

    def get(
        self,
        request,
    ):
        # --------------------------------------------------
        # QUERYSETS
        # --------------------------------------------------

        predictions = (
            Prediction.objects.filter(
                user=request.user
            )
        )

        batches = (
            PredictionBatch.objects.filter(
                user=request.user
            )
        )

        # --------------------------------------------------
        # STATISTIQUES PRÉDICTIONS
        # --------------------------------------------------

        prediction_stats = (
            predictions.aggregate(
                total=Count(
                    "id"
                ),
                churn_count=Count(
                    "id",
                    filter=Q(
                        prediction=(
                            Prediction
                            .PREDICTION_CHURN
                        )
                    ),
                ),
                no_churn_count=Count(
                    "id",
                    filter=Q(
                        prediction=(
                            Prediction
                            .PREDICTION_NO_CHURN
                        )
                    ),
                ),
                average_probability=Avg(
                    "churn_probability"
                ),
                low_risk_count=Count(
                    "id",
                    filter=Q(
                        risk_level=(
                            Prediction.RISK_LOW
                        )
                    ),
                ),
                medium_risk_count=Count(
                    "id",
                    filter=Q(
                        risk_level=(
                            Prediction
                            .RISK_MEDIUM
                        )
                    ),
                ),
                high_risk_count=Count(
                    "id",
                    filter=Q(
                        risk_level=(
                            Prediction.RISK_HIGH
                        )
                    ),
                ),
                last_prediction_at=Max(
                    "created_at"
                ),
            )
        )

        # --------------------------------------------------
        # STATISTIQUES BATCH
        # --------------------------------------------------

        batch_stats = (
            batches.aggregate(
                total_batches=Count(
                    "id"
                ),
                total_rows=Sum(
                    "total_rows"
                ),
                successful_rows=Sum(
                    "successful_rows"
                ),
                failed_rows=Sum(
                    "failed_rows"
                ),
                last_batch_at=Max(
                    "created_at"
                ),
            )
        )

        # --------------------------------------------------
        # VALEURS NORMALISÉES
        # --------------------------------------------------

        total_predictions = (
            prediction_stats[
                "total"
            ]
            or 0
        )

        churn_count = (
            prediction_stats[
                "churn_count"
            ]
            or 0
        )

        no_churn_count = (
            prediction_stats[
                "no_churn_count"
            ]
            or 0
        )

        average_probability = (
            prediction_stats[
                "average_probability"
            ]
            or 0
        )

        low_risk_count = (
            prediction_stats[
                "low_risk_count"
            ]
            or 0
        )

        medium_risk_count = (
            prediction_stats[
                "medium_risk_count"
            ]
            or 0
        )

        high_risk_count = (
            prediction_stats[
                "high_risk_count"
            ]
            or 0
        )

        total_batches = (
            batch_stats[
                "total_batches"
            ]
            or 0
        )

        total_batch_rows = (
            batch_stats[
                "total_rows"
            ]
            or 0
        )

        successful_batch_rows = (
            batch_stats[
                "successful_rows"
            ]
            or 0
        )

        failed_batch_rows = (
            batch_stats[
                "failed_rows"
            ]
            or 0
        )

        # --------------------------------------------------
        # ORIGINE DES PRÉDICTIONS
        # --------------------------------------------------

        individual_prediction_count = (
            predictions.filter(
                batch__isnull=True
            ).count()
        )

        batch_prediction_count = (
            predictions.filter(
                batch__isnull=False
            ).count()
        )

        # --------------------------------------------------
        # RÉPONSE
        # --------------------------------------------------

        return Response(
            {
                "predictions": {
                    "total": (
                        total_predictions
                    ),
                    "churn_count": (
                        churn_count
                    ),
                    "no_churn_count": (
                        no_churn_count
                    ),
                    "churn_rate": (
                        calculate_percentage(
                            churn_count,
                            total_predictions,
                        )
                    ),
                    (
                        "average_churn_"
                        "probability_percent"
                    ): round(
                        average_probability
                        * 100,
                        2,
                    ),
                    "by_risk": {
                        "low": (
                            low_risk_count
                        ),
                        "medium": (
                            medium_risk_count
                        ),
                        "high": (
                            high_risk_count
                        ),
                    },
                    "by_source": {
                        "individual": (
                            individual_prediction_count
                        ),
                        "batch": (
                            batch_prediction_count
                        ),
                    },
                    "last_prediction_at": (
                        prediction_stats[
                            "last_prediction_at"
                        ]
                    ),
                },

                "batches": {
                    "total": (
                        total_batches
                    ),
                    "total_rows": (
                        total_batch_rows
                    ),
                    "successful_rows": (
                        successful_batch_rows
                    ),
                    "failed_rows": (
                        failed_batch_rows
                    ),
                    "success_rate": (
                        calculate_percentage(
                            successful_batch_rows,
                            total_batch_rows,
                        )
                    ),
                    "last_batch_at": (
                        batch_stats[
                            "last_batch_at"
                        ]
                    ),
                },
            },
            status=status.HTTP_200_OK,
        )


# ============================================================
# INFORMATIONS DU MODÈLE ML
# ============================================================

@extend_schema(
    tags=[
        "Modèle"
    ],
    summary=(
        "Informations sur le modèle ML"
    ),
    responses={
        200: OpenApiTypes.OBJECT,
        503: OpenApiTypes.OBJECT,
    },
)
class ModelInfoAPIView(APIView):
    """
    GET /api/v1/model/

    Retourne les informations publiques
    concernant le modèle ML actuellement
    utilisé par PredictAI.
    """

    permission_classes = [
        IsAuthenticated,
    ]

    def get(
        self,
        request,
    ):
        try:
            model_info = (
                get_model_info()
            )

        except MLEngineError:
            logger.exception(
                "Impossible de récupérer "
                "les informations du modèle."
            )

            return api_error_response(
                status_code=(
                    status
                    .HTTP_503_SERVICE_UNAVAILABLE
                ),
                code=(
                    "model_info_unavailable"
                ),
                message=(
                    "Les informations du modèle "
                    "sont temporairement "
                    "indisponibles."
                ),
            )

        except Exception:
            logger.exception(
                "Erreur inattendue pendant "
                "la récupération des "
                "informations du modèle."
            )

            return api_error_response(
                status_code=(
                    status
                    .HTTP_500_INTERNAL_SERVER_ERROR
                ),
                code="internal_error",
                message=(
                    "Une erreur interne est "
                    "survenue pendant la "
                    "récupération des "
                    "informations du modèle."
                ),
            )

        return Response(
            {
                "model_name": (
                    model_info[
                        "model_name"
                    ]
                ),
                "model_version": (
                    model_info[
                        "version"
                    ]
                ),
                "threshold": (
                    model_info[
                        "threshold"
                    ]
                ),
            },
            status=status.HTTP_200_OK,
        )