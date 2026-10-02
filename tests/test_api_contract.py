from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import (
    Token,
)
from rest_framework.test import APIClient

from apps.accounts.models import User


@pytest.fixture
def api_user(db):
    return User.objects.create_user(
        email="contract-api@test.com",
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
def test_api_root_is_public():
    client = APIClient()

    response = client.get(
        reverse(
            "api_root"
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        response.data[
            "version"
        ]
        == "v1"
    )

    assert (
        response.data[
            "name"
        ]
        == "PredictAI REST API"
    )


@pytest.mark.django_db
def test_api_documentation_is_public():
    client = APIClient()

    response = client.get(
        reverse(
            "api_docs"
        )
    )

    assert (
        response.status_code
        == status.HTTP_200_OK
    )

    assert (
        response.data[
            "api"
        ][
            "version"
        ]
        == "v1"
    )

    assert (
        "authentication"
        in response.data
    )

    assert (
        "endpoints"
        in response.data
    )

    assert (
        "prediction_payload"
        in response.data
    )


@pytest.mark.django_db
def test_missing_token_has_standard_error():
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
        == 401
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
def test_not_found_has_standard_error(
    authenticated_api_client,
):
    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:prediction_detail",
                kwargs={
                    "pk": 999999,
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
def test_method_not_allowed_has_standard_error(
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
            "error"
        ][
            "code"
        ]
        == "method_not_allowed"
    )


@pytest.mark.django_db
def test_validation_error_has_standard_format(
    authenticated_api_client,
):
    response = (
        authenticated_api_client.post(
            reverse(
                "api_predictions:predict"
            ),
            {},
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

    error = response.data[
        "error"
    ]

    assert (
        error[
            "code"
        ]
        == "validation_error"
    )

    assert (
        "gender"
        in error[
            "details"
        ]
    )


@pytest.mark.django_db
@patch(
    "apps.predictions.api_views."
    "get_model_info"
)
def test_model_failure_has_standard_error(
    mocked_model_info,
    authenticated_api_client,
):
    from apps.ml_engine.exceptions import (
        MLEngineError,
    )

    mocked_model_info.side_effect = (
        MLEngineError(
            "Model unavailable"
        )
    )

    response = (
        authenticated_api_client.get(
            reverse(
                "api_predictions:model_info"
            )
        )
    )

    assert (
        response.status_code
        == status.HTTP_503_SERVICE_UNAVAILABLE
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
        == "model_info_unavailable"
    )