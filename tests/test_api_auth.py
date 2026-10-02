from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import (
    Token,
)
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.predictions.models import (
    Prediction,
)


VALID_PREDICTION_PAYLOAD = {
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
    "model_name": "PredictAI Test",
    "model_version": "1.0.0",
}

def build_mock_explanation(
    *,
    customer_data,
    prediction_result,
):
    factor = {
        "feature": "Contract",
        "label": "Type de contrat",
        "description": (
            "Facteur SHAP utilisé "
            "pour le test."
        ),
        "raw_value": customer_data.get(
            "Contract"
        ),
        "value": "Mensuel",
        "shap_value": 0.5,
        "absolute_shap_value": 0.5,
        "contribution_share_percent": 100.0,
        "direction": "increase",
        "direction_label": (
            "Augmente le risque"
        ),
        "importance": "high",
        "importance_label": (
            "Influence forte"
        ),
        "is_engineered": False,
    }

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
        "top_factors": [factor],
        "factors": [factor],
    }


@pytest.fixture(autouse=True)
def mocked_api_explanation():
    with patch(
        (
            "apps.predictions."
            "api_views."
            "build_prediction_explanation_snapshot"
        ),
        side_effect=build_mock_explanation,
    ) as mocked_explanation:
        yield mocked_explanation


@pytest.fixture
def api_user(db):
    return User.objects.create_user(
        email="token@test.com",
        password="StrongPass123!",
        first_name="API",
        last_name="User",
    )


@pytest.mark.django_db
def test_token_endpoint_accepts_valid_credentials(
    api_user,
):
    client = APIClient()

    response = client.post(
        reverse(
            "api_accounts:token"
        ),
        {
            "email": "token@test.com",
            "password": (
                "StrongPass123!"
            ),
        },
        format="json",
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert "token" in response.data

    assert (
        response.data[
            "token_type"
        ]
        == "Token"
    )

    assert (
        response.data[
            "user"
        ][
            "email"
        ]
        == "token@test.com"
    )

    assert (
        Token.objects.filter(
            user=api_user
        ).exists()
    )


@pytest.mark.django_db
def test_token_endpoint_rejects_invalid_password(
    api_user,
):
    client = APIClient()

    response = client.post(
        reverse(
            "api_accounts:token"
        ),
        {
            "email": api_user.email,
            "password": (
                "WrongPassword123!"
            ),
        },
        format="json",
    )

    assert (
        response.status_code
        == status.HTTP_400_BAD_REQUEST
    )

    assert (
        Token.objects.filter(
            user=api_user
        ).exists()
        is False
    )


@pytest.mark.django_db
def test_token_endpoint_rejects_unknown_email():
    client = APIClient()

    response = client.post(
        reverse(
            "api_accounts:token"
        ),
        {
            "email": (
                "unknown@test.com"
            ),
            "password": (
                "StrongPass123!"
            ),
        },
        format="json",
    )

    assert (
        response.status_code
        == status.HTTP_400_BAD_REQUEST
    )


@pytest.mark.django_db
def test_token_endpoint_normalizes_email(
    api_user,
):
    client = APIClient()

    response = client.post(
        reverse(
            "api_accounts:token"
        ),
        {
            "email": (
                "TOKEN@TEST.COM"
            ),
            "password": (
                "StrongPass123!"
            ),
        },
        format="json",
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )


@pytest.mark.django_db
def test_repeated_login_returns_same_token(
    api_user,
):
    client = APIClient()

    payload = {
        "email": api_user.email,
        "password": (
            "StrongPass123!"
        ),
    }

    first_response = client.post(
        reverse(
            "api_accounts:token"
        ),
        payload,
        format="json",
    )

    second_response = client.post(
        reverse(
            "api_accounts:token"
        ),
        payload,
        format="json",
    )

    assert (
        first_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        second_response.status_code
        == status.HTTP_200_OK
    )

    assert (
        first_response.data[
            "token"
        ]
        == second_response.data[
            "token"
        ]
    )

    assert (
        Token.objects.filter(
            user=api_user
        ).count()
        == 1
    )


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.predict_churn"
)
def test_token_can_authenticate_prediction_api(
    mocked_predict,
    api_user,
):
    mocked_predict.return_value = (
        MOCK_PREDICTION_RESULT
    )

    token = Token.objects.create(
        user=api_user
    )

    client = APIClient()

    client.credentials(
        HTTP_AUTHORIZATION=(
            f"Token {token.key}"
        )
    )

    response = client.post(
        reverse(
            "api_predictions:predict"
        ),
        VALID_PREDICTION_PAYLOAD,
        format="json",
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


@pytest.mark.django_db
def test_prediction_api_without_token_returns_401():
    client = APIClient()

    response = client.post(
        reverse(
            "api_predictions:predict"
        ),
        VALID_PREDICTION_PAYLOAD,
        format="json",
    )

    assert (
        response.status_code
        == status.HTTP_401_UNAUTHORIZED
    )


@pytest.mark.django_db
def test_token_can_be_revoked(
    api_user,
):
    token = Token.objects.create(
        user=api_user
    )

    client = APIClient()

    client.credentials(
        HTTP_AUTHORIZATION=(
            f"Token {token.key}"
        )
    )

    response = client.post(
        reverse(
            "api_accounts:token_revoke"
        ),
        {},
        format="json",
    )

    assert (
        response.status_code
        == status.HTTP_204_NO_CONTENT
    )

    assert (
        Token.objects.filter(
            user=api_user
        ).exists()
        is False
    )

    # Le même token ne doit plus
    # permettre d'accéder à l'API.
    response = client.post(
        reverse(
            "api_predictions:predict"
        ),
        VALID_PREDICTION_PAYLOAD,
        format="json",
    )

    assert (
        response.status_code
        == status.HTTP_401_UNAUTHORIZED
    )