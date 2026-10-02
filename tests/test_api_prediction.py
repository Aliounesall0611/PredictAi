from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.ml_engine.exceptions import MLEngineError
from apps.predictions.models import Prediction


# ============================================================
# DONNÉES
# ============================================================


VALID_PAYLOAD = {
    "gender": "Female",
    "SeniorCitizen": "No",
    "Partner": "Yes",
    "Dependents": "No",
    "tenure": 12,
    "PhoneService": "Yes",
    "MultipleLines": "No",
    "InternetService": "Fiber optic",
    "OnlineSecurity": "No",
    "OnlineBackup": "Yes",
    "DeviceProtection": "No",
    "TechSupport": "No",
    "StreamingTV": "Yes",
    "StreamingMovies": "Yes",
    "Contract": "Month-to-month",
    "PaperlessBilling": "Yes",
    "PaymentMethod": "Electronic check",
    "MonthlyCharges": "89.50",
    "TotalCharges": "1074.00",
}


MOCK_PREDICTION_RESULT = {
    "prediction": 1,
    "prediction_label": "Churn",
    "churn_probability": 0.82,
    "churn_probability_percent": 82.0,
    "threshold": 0.45,
    "model_name": "PredictAI Churn Test",
    "model_version": "1.0.0",
}


# ============================================================
# MOCK SHAP
# ============================================================


def build_mock_explanation(
    *,
    customer_data,
    prediction_result,
):
    """
    Construit une explication SHAP factice
    cohérente avec predict_churn() mocké.

    Les véritables calculs SHAP sont testés
    dans test_explainability.py.
    """

    factor_definitions = [
        (
            "Contract",
            "Type de contrat",
            "Mensuel",
            0.60,
            30.0,
            "increase",
            "Augmente le risque",
            "high",
            "Influence forte",
        ),
        (
            "tenure",
            "Ancienneté du client",
            "12 mois",
            0.50,
            25.0,
            "increase",
            "Augmente le risque",
            "high",
            "Influence forte",
        ),
        (
            "MonthlyCharges",
            "Frais mensuels",
            "89,50",
            0.40,
            20.0,
            "increase",
            "Augmente le risque",
            "medium",
            "Influence modérée",
        ),
        (
            "OnlineSecurity",
            "Sécurité en ligne",
            "Non",
            0.30,
            15.0,
            "increase",
            "Augmente le risque",
            "medium",
            "Influence modérée",
        ),
        (
            "InternetService",
            "Type de service Internet",
            "Fibre optique",
            -0.20,
            10.0,
            "decrease",
            "Réduit le risque",
            "medium",
            "Influence modérée",
        ),
    ]

    factors = []

    for (
        feature,
        label,
        value,
        shap_value,
        share,
        direction,
        direction_label,
        importance,
        importance_label,
    ) in factor_definitions:

        factors.append(
            {
                "feature": feature,
                "label": label,
                "description": (
                    "Facteur utilisé dans "
                    "l'explication de test."
                ),
                "raw_value": (
                    customer_data.get(
                        feature
                    )
                ),
                "value": value,
                "shap_value": shap_value,
                "absolute_shap_value": abs(
                    shap_value
                ),
                "contribution_share_percent": (
                    share
                ),
                "direction": direction,
                "direction_label": (
                    direction_label
                ),
                "importance": importance,
                "importance_label": (
                    importance_label
                ),
                "is_engineered": False,
            }
        )

    return {
        "schema_version": 1,
        "method": "SHAP TreeExplainer",
        "model_name": (
            prediction_result[
                "model_name"
            ]
        ),
        "model_version": (
            prediction_result[
                "model_version"
            ]
        ),
        "prediction": (
            prediction_result[
                "prediction"
            ]
        ),
        "prediction_label": (
            prediction_result[
                "prediction_label"
            ]
        ),
        "churn_probability": (
            prediction_result[
                "churn_probability"
            ]
        ),
        "churn_probability_percent": (
            prediction_result[
                "churn_probability_percent"
            ]
        ),
        "threshold": (
            prediction_result[
                "threshold"
            ]
        ),
        "base_value": 0.0,
        "raw_model_output": 0.0,
        "reconstructed_probability": (
            prediction_result[
                "churn_probability"
            ]
        ),
        "reconstructed_probability_percent": (
            prediction_result[
                "churn_probability_percent"
            ]
        ),
        "feature_count": 22,
        "transformed_feature_count": 53,
        "top_factors": factors,
        "factors": factors,
    }


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def api_user(db):
    return User.objects.create_user(
        email="api@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def other_api_user(db):
    return User.objects.create_user(
        email="other-api@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def authenticated_api_client(
    api_user,
):
    client = APIClient()

    client.force_authenticate(
        user=api_user
    )

    return client


@pytest.fixture(autouse=True)
def mocked_api_explanation():
    """
    Les tests API mockent déjà predict_churn().

    SHAP doit donc être mocké au même niveau
    afin de ne pas comparer une prédiction
    factice au véritable modèle XGBoost.
    """

    with patch(
        (
            "apps.predictions."
            "api_views."
            "build_prediction_explanation_snapshot"
        ),
        side_effect=build_mock_explanation,
    ) as mocked_explanation:
        yield mocked_explanation


# ============================================================
# AUTHENTIFICATION
# ============================================================


@pytest.mark.django_db
def test_api_predict_requires_authentication():
    client = APIClient()

    response = client.post(
        reverse(
            "api_predictions:predict"
        ),
        VALID_PAYLOAD,
        format="json",
    )

    assert (
        response.status_code
        == status.HTTP_401_UNAUTHORIZED
    )

    assert (
        Prediction.objects.count()
        == 0
    )


# ============================================================
# CRÉATION
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.predict_churn"
)
def test_api_predict_creates_prediction(
    mocked_predict,
    authenticated_api_client,
    api_user,
):
    mocked_predict.return_value = (
        MOCK_PREDICTION_RESULT
    )

    response = (
        authenticated_api_client.post(
            reverse(
                "api_predictions:predict"
            ),
            VALID_PAYLOAD,
            format="json",
        )
    )

    assert (
        response.status_code
        == status.HTTP_201_CREATED
    )

    assert (
        Prediction.objects.filter(
            user=api_user
        ).count()
        == 1
    )

    prediction = (
        Prediction.objects.get(
            user=api_user
        )
    )

    assert prediction.batch is None

    assert (
        prediction.prediction
        == 1
    )

    assert (
        prediction.prediction_label
        == "Churn"
    )

    assert (
        prediction.churn_probability
        == pytest.approx(0.82)
    )

    assert (
        prediction.risk_level
        == Prediction.RISK_HIGH
    )


# ============================================================
# PERSISTANCE SHAP
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.predict_churn"
)
def test_api_predict_persists_shap_explanation(
    mocked_predict,
    mocked_api_explanation,
    authenticated_api_client,
    api_user,
):
    mocked_predict.return_value = (
        MOCK_PREDICTION_RESULT
    )

    response = (
        authenticated_api_client.post(
            reverse(
                "api_predictions:predict"
            ),
            VALID_PAYLOAD,
            format="json",
        )
    )

    assert (
        response.status_code
        == status.HTTP_201_CREATED
    )

    prediction = (
        Prediction.objects.get(
            user=api_user
        )
    )

    assert (
        prediction.has_explanation
        is True
    )

    explanation = (
        prediction.explanation
    )

    assert (
        explanation[
            "schema_version"
        ]
        == 1
    )

    assert (
        explanation[
            "method"
        ]
        == "SHAP TreeExplainer"
    )

    assert (
        explanation[
            "model_name"
        ]
        == "PredictAI Churn Test"
    )

    assert (
        explanation[
            "model_version"
        ]
        == "1.0.0"
    )

    assert (
        explanation[
            "prediction"
        ]
        == 1
    )

    assert (
        explanation[
            "churn_probability"
        ]
        == pytest.approx(0.82)
    )

    assert (
        len(
            explanation[
                "top_factors"
            ]
        )
        == 5
    )

    assert (
        explanation[
            "feature_count"
        ]
        == 22
    )

    assert (
        explanation[
            "transformed_feature_count"
        ]
        == 53
    )

    mocked_api_explanation.assert_called_once()


# ============================================================
# JSON
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.predict_churn"
)
def test_api_predict_returns_expected_json(
    mocked_predict,
    authenticated_api_client,
):
    mocked_predict.return_value = (
        MOCK_PREDICTION_RESULT
    )

    response = (
        authenticated_api_client.post(
            reverse(
                "api_predictions:predict"
            ),
            VALID_PAYLOAD,
            format="json",
        )
    )

    assert (
        response.status_code
        == status.HTTP_201_CREATED
    )

    assert (
        response.data[
            "prediction"
        ]
        == 1
    )

    assert (
        response.data[
            "prediction_label"
        ]
        == "Churn"
    )

    assert (
        response.data[
            "risk_level"
        ]
        == "high"
    )

    assert (
        response.data[
            "churn_probability"
        ]
        == pytest.approx(0.82)
    )

    assert (
        response.data[
            "churn_probability_percent"
        ]
        == pytest.approx(82.0)
    )

    assert (
        response.data[
            "threshold"
        ]
        == pytest.approx(0.45)
    )

    assert (
        response.data[
            "model_version"
        ]
        == "1.0.0"
    )

    assert (
        "id"
        in response.data
    )

    assert (
        "created_at"
        in response.data
    )


# ============================================================
# NORMALISATION
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.predict_churn"
)
def test_api_predict_sends_normalized_data_to_ml(
    mocked_predict,
    mocked_api_explanation,
    authenticated_api_client,
):
    mocked_predict.return_value = (
        MOCK_PREDICTION_RESULT
    )

    response = (
        authenticated_api_client.post(
            reverse(
                "api_predictions:predict"
            ),
            VALID_PAYLOAD,
            format="json",
        )
    )

    assert (
        response.status_code
        == status.HTTP_201_CREATED
    )

    customer_data = (
        mocked_predict.call_args.args[0]
    )

    assert isinstance(
        customer_data[
            "MonthlyCharges"
        ],
        float,
    )

    assert isinstance(
        customer_data[
            "TotalCharges"
        ],
        float,
    )

    assert (
        customer_data[
            "MonthlyCharges"
        ]
        == 89.50
    )

    assert (
        customer_data[
            "TotalCharges"
        ]
        == 1074.00
    )

    shap_customer_data = (
        mocked_api_explanation
        .call_args
        .kwargs[
            "customer_data"
        ]
    )

    assert (
        shap_customer_data
        == customer_data
    )

    assert (
        mocked_api_explanation
        .call_args
        .kwargs[
            "prediction_result"
        ]
        == MOCK_PREDICTION_RESULT
    )


# ============================================================
# VALIDATION
# ============================================================


@pytest.mark.django_db
def test_api_predict_missing_field_is_rejected(
    authenticated_api_client,
):
    payload = (
        VALID_PAYLOAD.copy()
    )

    payload.pop(
        "gender"
    )

    response = (
        authenticated_api_client.post(
            reverse(
                "api_predictions:predict"
            ),
            payload,
            format="json",
        )
    )

    assert (
        response.status_code
        == status.HTTP_400_BAD_REQUEST
    )

    assert (
        response.data[
            "success"
        ]
        is False
    )

    assert (
        response.data[
            "error"
        ][
            "status_code"
        ]
        == 400
    )

    assert (
        response.data[
            "error"
        ][
            "code"
        ]
        == "validation_error"
    )

    assert (
        "gender"
        in response.data[
            "error"
        ][
            "details"
        ]
    )

    assert (
        Prediction.objects.count()
        == 0
    )


# ============================================================
# RÈGLES MÉTIER
# ============================================================


@pytest.mark.django_db
def test_api_predict_business_rules_are_enforced(
    authenticated_api_client,
):
    payload = (
        VALID_PAYLOAD.copy()
    )

    payload[
        "PhoneService"
    ] = "No"

    payload[
        "MultipleLines"
    ] = "No"

    response = (
        authenticated_api_client.post(
            reverse(
                "api_predictions:predict"
            ),
            payload,
            format="json",
        )
    )

    assert (
        response.status_code
        == status.HTTP_400_BAD_REQUEST
    )

    assert (
        response.data[
            "success"
        ]
        is False
    )

    assert (
        response.data[
            "error"
        ][
            "status_code"
        ]
        == 400
    )

    assert (
        response.data[
            "error"
        ][
            "code"
        ]
        == "validation_error"
    )

    assert (
        "MultipleLines"
        in response.data[
            "error"
        ][
            "details"
        ]
    )

    assert (
        Prediction.objects.count()
        == 0
    )


# ============================================================
# UTILISATEUR
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.predict_churn"
)
def test_api_prediction_belongs_to_authenticated_user(
    mocked_predict,
    authenticated_api_client,
    api_user,
    other_api_user,
):
    mocked_predict.return_value = (
        MOCK_PREDICTION_RESULT
    )

    response = (
        authenticated_api_client.post(
            reverse(
                "api_predictions:predict"
            ),
            VALID_PAYLOAD,
            format="json",
        )
    )

    assert (
        response.status_code
        == status.HTTP_201_CREATED
    )

    assert (
        Prediction.objects.filter(
            user=api_user
        ).count()
        == 1
    )

    assert (
        Prediction.objects.filter(
            user=other_api_user
        ).count()
        == 0
    )


# ============================================================
# PANNE SHAP
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.predict_churn"
)
def test_api_predict_explanation_failure_returns_503(
    mocked_predict,
    mocked_api_explanation,
    authenticated_api_client,
):
    mocked_predict.return_value = (
        MOCK_PREDICTION_RESULT
    )

    mocked_api_explanation.side_effect = (
        MLEngineError(
            "SHAP indisponible"
        )
    )

    response = (
        authenticated_api_client.post(
            reverse(
                "api_predictions:predict"
            ),
            VALID_PAYLOAD,
            format="json",
        )
    )

    assert (
        response.status_code
        == (
            status
            .HTTP_503_SERVICE_UNAVAILABLE
        )
    )

    assert (
        response.data[
            "success"
        ]
        is False
    )

    assert (
        response.data[
            "error"
        ][
            "code"
        ]
        == "ml_engine_unavailable"
    )

    assert (
        Prediction.objects.count()
        == 0
    )


# ============================================================
# GET INTERDIT
# ============================================================


@pytest.mark.django_db
def test_api_predict_does_not_accept_get(
    authenticated_api_client,
):
    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:predict"
            )
        )
    )

    assert (
        response.status_code
        == status.HTTP_405_METHOD_NOT_ALLOWED
    )

    assert (
        response.data[
            "success"
        ]
        is False
    )

    assert (
        response.data[
            "error"
        ][
            "code"
        ]
        == "method_not_allowed"
    )