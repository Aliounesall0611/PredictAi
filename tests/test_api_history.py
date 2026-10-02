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
    """
    Crée rapidement une prédiction
    utilisable dans les tests API.
    """

    return Prediction.objects.create(
        user=user,
        batch=batch,
        input_data={
            "gender": "Female",
            "tenure": 12,
        },
        prediction=prediction,
        prediction_label=(
            "Churn"
            if prediction == 1
            else "No Churn"
        ),
        churn_probability=probability,
        risk_level=risk_level,
        threshold=0.45,
        model_name="PredictAI Test",
        model_version="1.0.0",
    )


@pytest.fixture
def api_user(db):
    return User.objects.create_user(
        email="history-api@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def other_api_user(db):
    return User.objects.create_user(
        email="other-history-api@test.com",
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
def test_prediction_history_requires_authentication():
    client = APIClient()

    response = client.get(
        reverse(
            "api_predictions:prediction_list"
        )
    )

    assert (
        response.status_code
        == status.HTTP_401_UNAUTHORIZED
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
        in {
            "authentication_required",
            "authentication_failed",
        }
    )


@pytest.mark.django_db
def test_prediction_history_only_returns_current_user(
    authenticated_api_client,
    api_user,
    other_api_user,
):
    mine = create_prediction(
        user=api_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=other_api_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:prediction_list"
            )
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        response.data[
            "count"
        ]
        == 1
    )

    assert (
        len(
            response.data[
                "results"
            ]
        )
        == 1
    )

    assert (
        response.data[
            "results"
        ][0][
            "id"
        ]
        == mine.id
    )


@pytest.mark.django_db
def test_prediction_history_is_paginated(
    authenticated_api_client,
    api_user,
):
    for _ in range(15):
        create_prediction(
            user=api_user,
            probability=0.20,
            prediction=0,
            risk_level="low",
        )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:prediction_list"
            )
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        response.data[
            "count"
        ]
        == 15
    )

    assert (
        len(
            response.data[
                "results"
            ]
        )
        == 10
    )

    assert (
        response.data[
            "next"
        ]
        is not None
    )


@pytest.mark.django_db
def test_prediction_history_accepts_page_size(
    authenticated_api_client,
    api_user,
):
    for _ in range(8):
        create_prediction(
            user=api_user,
            probability=0.20,
            prediction=0,
            risk_level="low",
        )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:prediction_list"
            ),
            {
                "page_size": 3,
            },
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        len(
            response.data[
                "results"
            ]
        )
        == 3
    )


@pytest.mark.django_db
def test_prediction_history_filters_risk(
    authenticated_api_client,
    api_user,
):
    low_prediction = create_prediction(
        user=api_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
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
                "api_predictions:prediction_list"
            ),
            {
                "risk_level": "low",
            },
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        response.data[
            "count"
        ]
        == 1
    )

    assert (
        response.data[
            "results"
        ][0][
            "id"
        ]
        == low_prediction.id
    )

    assert (
        response.data[
            "results"
        ][0][
            "risk_level"
        ]
        == "low"
    )


@pytest.mark.django_db
def test_prediction_history_filters_prediction(
    authenticated_api_client,
    api_user,
):
    create_prediction(
        user=api_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    churn_prediction = (
        create_prediction(
            user=api_user,
            probability=0.90,
            prediction=1,
            risk_level="high",
        )
    )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:prediction_list"
            ),
            {
                "prediction": "1",
            },
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        response.data[
            "count"
        ]
        == 1
    )

    assert (
        response.data[
            "results"
        ][0][
            "id"
        ]
        == churn_prediction.id
    )

    assert (
        response.data[
            "results"
        ][0][
            "prediction"
        ]
        == 1
    )


@pytest.mark.django_db
def test_prediction_history_filters_batch(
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

    batch_prediction = (
        create_prediction(
            user=api_user,
            probability=0.80,
            prediction=1,
            risk_level="high",
            batch=batch,
        )
    )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:prediction_list"
            ),
            {
                "batch": "true",
            },
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        response.data[
            "count"
        ]
        == 1
    )

    assert (
        response.data[
            "results"
        ][0][
            "id"
        ]
        == batch_prediction.id
    )

    assert (
        response.data[
            "results"
        ][0][
            "batch_id"
        ]
        == batch.id
    )


@pytest.mark.django_db
def test_prediction_detail_loads_for_owner(
    authenticated_api_client,
    api_user,
):
    prediction = create_prediction(
        user=api_user,
        probability=0.82,
        prediction=1,
        risk_level="high",
    )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:prediction_detail",
                kwargs={
                    "pk": prediction.pk,
                },
            )
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        response.data[
            "id"
        ]
        == prediction.id
    )

    assert (
        response.data[
            "risk_level"
        ]
        == "high"
    )

    assert (
        "input_data"
        in response.data
    )

    assert (
        response.data[
            "input_data"
        ][
            "gender"
        ]
        == "Female"
    )


@pytest.mark.django_db
def test_prediction_detail_hidden_from_other_user(
    authenticated_api_client,
    other_api_user,
):
    prediction = create_prediction(
        user=other_api_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:prediction_detail",
                kwargs={
                    "pk": prediction.pk,
                },
            )
        )
    )

    assert (
        response.status_code
        == status.HTTP_404_NOT_FOUND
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
        == "not_found"
    )


@pytest.mark.django_db
def test_invalid_risk_filter_returns_400(
    authenticated_api_client,
):
    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:prediction_list"
            ),
            {
                "risk_level": "danger",
            },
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

    # Le filtre invalide concerne
    # risk_level, pas MultipleLines.
    assert (
        "risk_level"
        in response.data[
            "error"
        ][
            "details"
        ]
    )