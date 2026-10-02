import pytest

from apps.predictions.forms import (
    ChurnPredictionForm,
)


@pytest.fixture
def valid_form_data():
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


def test_prediction_form_valid(
    valid_form_data,
):
    form = ChurnPredictionForm(
        data=valid_form_data
    )

    assert form.is_valid(), form.errors


def test_tenure_cannot_exceed_72(
    valid_form_data,
):
    valid_form_data[
        "tenure"
    ] = 100

    form = ChurnPredictionForm(
        data=valid_form_data
    )

    assert not form.is_valid()

    assert (
        "tenure"
        in form.errors
    )


def test_phone_service_consistency(
    valid_form_data,
):
    valid_form_data[
        "PhoneService"
    ] = "No"

    valid_form_data[
        "MultipleLines"
    ] = "Yes"

    form = ChurnPredictionForm(
        data=valid_form_data
    )

    assert not form.is_valid()

    assert (
        "MultipleLines"
        in form.errors
    )


def test_no_internet_consistency(
    valid_form_data,
):
    valid_form_data[
        "InternetService"
    ] = "No"

    valid_form_data[
        "OnlineSecurity"
    ] = "Yes"

    form = ChurnPredictionForm(
        data=valid_form_data
    )

    assert not form.is_valid()

    assert (
        "OnlineSecurity"
        in form.errors
    )