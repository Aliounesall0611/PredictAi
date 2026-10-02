from rest_framework import serializers

from .forms import (
    CONTRACT_CHOICES,
    GENDER_CHOICES,
    INTERNET_OPTION_CHOICES,
    INTERNET_SERVICE_CHOICES,
    MULTIPLE_LINES_CHOICES,
    PAYMENT_METHOD_CHOICES,
    SENIOR_CITIZEN_CHOICES,
    YES_NO_CHOICES,
    ChurnPredictionForm,
)
from .models import Prediction


# ============================================================
# ENTRÉE PRÉDICTION
# ============================================================


class ChurnPredictionInputSerializer(
    serializers.Serializer
):
    """
    Valide les données reçues par
    l'API de prédiction PredictAI.
    """

    gender = serializers.ChoiceField(
        choices=GENDER_CHOICES
    )

    SeniorCitizen = serializers.ChoiceField(
        choices=SENIOR_CITIZEN_CHOICES
    )

    Partner = serializers.ChoiceField(
        choices=YES_NO_CHOICES
    )

    Dependents = serializers.ChoiceField(
        choices=YES_NO_CHOICES
    )

    tenure = serializers.IntegerField(
        min_value=0,
        max_value=72,
    )

    PhoneService = serializers.ChoiceField(
        choices=YES_NO_CHOICES
    )

    MultipleLines = serializers.ChoiceField(
        choices=MULTIPLE_LINES_CHOICES
    )

    InternetService = serializers.ChoiceField(
        choices=INTERNET_SERVICE_CHOICES
    )

    OnlineSecurity = serializers.ChoiceField(
        choices=INTERNET_OPTION_CHOICES
    )

    OnlineBackup = serializers.ChoiceField(
        choices=INTERNET_OPTION_CHOICES
    )

    DeviceProtection = serializers.ChoiceField(
        choices=INTERNET_OPTION_CHOICES
    )

    TechSupport = serializers.ChoiceField(
        choices=INTERNET_OPTION_CHOICES
    )

    StreamingTV = serializers.ChoiceField(
        choices=INTERNET_OPTION_CHOICES
    )

    StreamingMovies = serializers.ChoiceField(
        choices=INTERNET_OPTION_CHOICES
    )

    Contract = serializers.ChoiceField(
        choices=CONTRACT_CHOICES
    )

    PaperlessBilling = serializers.ChoiceField(
        choices=YES_NO_CHOICES
    )

    PaymentMethod = serializers.ChoiceField(
        choices=PAYMENT_METHOD_CHOICES
    )

    MonthlyCharges = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=0,
    )

    TotalCharges = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
    )

    def validate(self, attrs):
        """
        Réutilise les règles métier
        du formulaire Django.
        """

        django_form = ChurnPredictionForm(
            data=attrs
        )

        if django_form.is_valid():
            return attrs

        api_errors = {}

        form_errors = (
            django_form.errors.get_json_data()
        )

        for field_name, errors in (
            form_errors.items()
        ):
            if field_name == "__all__":
                api_field_name = (
                    "non_field_errors"
                )
            else:
                api_field_name = (
                    field_name
                )

            api_errors[
                api_field_name
            ] = [
                error["message"]
                for error in errors
            ]

        raise serializers.ValidationError(
            api_errors
        )


# ============================================================
# RÉSULTAT IMMÉDIAT D'UNE PRÉDICTION
# ============================================================


class PredictionResultSerializer(
    serializers.ModelSerializer
):
    """
    Réponse retournée après
    POST /api/v1/predict/.
    """

    churn_probability_percent = (
        serializers.SerializerMethodField()
    )

    class Meta:
        model = Prediction

        fields = (
            "id",
            "prediction",
            "prediction_label",
            "churn_probability",
            "churn_probability_percent",
            "risk_level",
            "threshold",
            "model_name",
            "model_version",
            "created_at",
        )

        read_only_fields = fields

    def get_churn_probability_percent(
        self,
        obj,
    ):
        return obj.probability_percent


# ============================================================
# HISTORIQUE - LISTE
# ============================================================


class PredictionListSerializer(
    serializers.ModelSerializer
):
    """
    Version légère utilisée
    dans l'historique API.
    """

    churn_probability_percent = (
        serializers.SerializerMethodField()
    )

    batch_id = serializers.IntegerField(
        source="batch.id",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Prediction

        fields = (
            "id",
            "prediction",
            "prediction_label",
            "churn_probability",
            "churn_probability_percent",
            "risk_level",
            "model_name",
            "model_version",
            "batch_id",
            "created_at",
        )

        read_only_fields = fields

    def get_churn_probability_percent(
        self,
        obj,
    ):
        return obj.probability_percent


# ============================================================
# HISTORIQUE - DÉTAIL
# ============================================================


class PredictionDetailSerializer(
    serializers.ModelSerializer
):
    """
    Version complète d'une prédiction
    accessible depuis l'API.
    """

    churn_probability_percent = (
        serializers.SerializerMethodField()
    )

    batch_id = serializers.IntegerField(
        source="batch.id",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Prediction

        fields = (
            "id",
            "input_data",
            "prediction",
            "prediction_label",
            "churn_probability",
            "churn_probability_percent",
            "risk_level",
            "threshold",
            "model_name",
            "model_version",
            "batch_id",
            "created_at",
        )

        read_only_fields = fields

    def get_churn_probability_percent(
        self,
        obj,
    ):
        return obj.probability_percent