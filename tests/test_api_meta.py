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
    PredictionBatch,
)


def create_prediction(
    user,
    probability,
    prediction,
    risk_level,
    batch=None,
):
    return Prediction.objects.create(
        user=user,
        batch=batch,
        input_data={},
        prediction=prediction,
        prediction_label=(
            "Churn"
            if prediction == 1
            else "No Churn"
        ),
        churn_probability=probability,
        risk_level=risk_level,
        threshold=0.45,
        model_name="Test Model",
        model_version="1.0.0",
    )


@pytest.fixture
def api_user(db):
    return User.objects.create_user(
        email="meta-api@test.com",
        password="StrongPass123!",
        first_name="Alioune",
        last_name="Test",
    )


@pytest.fixture
def other_api_user(db):
    return User.objects.create_user(
        email="other-meta@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def authenticated_api_client(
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

    return client


@pytest.mark.django_db
def test_me_requires_authentication():
    client = APIClient()

    response = client.get(
        reverse(
            "api_current_user"
        )
    )

    assert (
        response.status_code
        == status.HTTP_401_UNAUTHORIZED
    )


@pytest.mark.django_db
def test_me_returns_current_user(
    authenticated_api_client,
    api_user,
):
    response = (
        authenticated_api_client.get(
            reverse(
                "api_current_user"
            )
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        response.data["id"]
        == api_user.id
    )

    assert (
        response.data["email"]
        == api_user.email
    )

    assert (
        response.data["first_name"]
        == "Alioune"
    )

    assert (
        response.data["role"]
        == api_user.role
    )

    assert (
        "password"
        not in response.data
    )


@pytest.mark.django_db
def test_stats_requires_authentication():
    client = APIClient()

    response = client.get(
        reverse(
            "api_predictions:stats"
        )
    )

    assert (
        response.status_code
        == status.HTTP_401_UNAUTHORIZED
    )


@pytest.mark.django_db
def test_stats_only_use_current_user(
    authenticated_api_client,
    api_user,
    other_api_user,
):
    create_prediction(
        user=api_user,
        probability=0.80,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=api_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=other_api_user,
        probability=0.95,
        prediction=1,
        risk_level="high",
    )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:stats"
            )
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    predictions = (
        response.data[
            "predictions"
        ]
    )

    assert (
        predictions["total"]
        == 2
    )

    assert (
        predictions[
            "churn_count"
        ]
        == 1
    )

    assert (
        predictions[
            "no_churn_count"
        ]
        == 1
    )

    assert (
        predictions[
            "churn_rate"
        ]
        == 50.0
    )

    assert (
        predictions[
            "average_churn_probability_percent"
        ]
        == 50.0
    )


@pytest.mark.django_db
def test_stats_return_risk_distribution(
    authenticated_api_client,
    api_user,
):
    create_prediction(
        user=api_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=api_user,
        probability=0.50,
        prediction=0,
        risk_level="medium",
    )

    create_prediction(
        user=api_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:stats"
            )
        )
    )

    risk = (
        response.data[
            "predictions"
        ][
            "by_risk"
        ]
    )

    assert risk == {
        "low": 1,
        "medium": 1,
        "high": 1,
    }


@pytest.mark.django_db
def test_stats_distinguish_individual_and_batch(
    authenticated_api_client,
    api_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=api_user,
            original_filename=(
                "clients.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_COMPLETED
            ),
            total_rows=1,
            successful_rows=1,
        )
    )

    create_prediction(
        user=api_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=api_user,
        probability=0.80,
        prediction=1,
        risk_level="high",
        batch=batch,
    )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:stats"
            )
        )
    )

    sources = (
        response.data[
            "predictions"
        ][
            "by_source"
        ]
    )

    assert sources[
        "individual"
    ] == 1

    assert sources[
        "batch"
    ] == 1


@pytest.mark.django_db
def test_stats_return_batch_statistics(
    authenticated_api_client,
    api_user,
):
    PredictionBatch.objects.create(
        user=api_user,
        original_filename=(
            "clients.csv"
        ),
        status=(
            PredictionBatch
            .STATUS_COMPLETED
        ),
        total_rows=10,
        successful_rows=8,
        failed_rows=2,
        churn_count=3,
        no_churn_count=5,
    )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:stats"
            )
        )
    )

    batches = response.data[
        "batches"
    ]

    assert batches[
        "total"
    ] == 1

    assert batches[
        "total_rows"
    ] == 10

    assert batches[
        "successful_rows"
    ] == 8

    assert batches[
        "failed_rows"
    ] == 2

    assert batches[
        "success_rate"
    ] == 80.0


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views.get_model_info"
)
def test_model_info_endpoint(
    mocked_model_info,
    authenticated_api_client,
):
    mocked_model_info.return_value = {
        "model_name": (
            "PredictAI Churn"
        ),
        "version": "1.0.0",
        "threshold": 0.45,
    }

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:model_info"
            )
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        response.data[
            "model_name"
        ]
        == "PredictAI Churn"
    )

    assert (
        response.data[
            "model_version"
        ]
        == "1.0.0"
    )

    assert (
        response.data[
            "threshold"
        ]
        == pytest.approx(
            0.45
        )
    )


@pytest.mark.django_db
def test_model_info_requires_authentication():
    client = APIClient()

    response = client.get(
        reverse(
            "api_predictions:model_info"
        )
    )

    assert (
        response.status_code
        == status.HTTP_401_UNAUTHORIZED
    )