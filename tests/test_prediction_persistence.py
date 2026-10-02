import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.models import Prediction


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="history@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def authenticated_client(
    client,
    user,
):
    client.force_login(user)
    return client


@pytest.fixture
def valid_prediction_data():
    return {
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


@pytest.mark.django_db
def test_successful_prediction_is_saved(
    authenticated_client,
    user,
    valid_prediction_data,
):
    assert Prediction.objects.count() == 0

    response = authenticated_client.post(
        reverse(
            "predictions:predict"
        ),
        data=valid_prediction_data,
    )

    assert response.status_code == 200

    assert Prediction.objects.count() == 1

    prediction = Prediction.objects.get()

    assert prediction.user == user

    assert prediction.prediction in {
        0,
        1,
    }

    assert (
        0.0
        <= prediction.churn_probability
        <= 1.0
    )

    assert prediction.risk_level in {
        "low",
        "medium",
        "high",
    }

    assert prediction.model_name
    assert prediction.model_version

    assert prediction.input_data[
        "gender"
    ] == "Female"

    assert prediction.input_data[
        "InternetService"
    ] == "Fiber optic"


@pytest.mark.django_db
def test_invalid_form_is_not_saved(
    authenticated_client,
    valid_prediction_data,
):
    valid_prediction_data[
        "tenure"
    ] = 100

    response = authenticated_client.post(
        reverse(
            "predictions:predict"
        ),
        data=valid_prediction_data,
    )

    assert response.status_code == 200

    assert Prediction.objects.count() == 0