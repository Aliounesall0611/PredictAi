import pandas as pd
import pytest

from apps.ml_engine.exceptions import (
    InvalidPredictionInputError,
)
from apps.ml_engine.features import (
    FINAL_MODEL_COLUMNS,
    prepare_features,
)
from apps.ml_engine.services import (
    get_model_info,
    load_model_bundle,
    predict_churn,
)


@pytest.fixture
def sample_customer():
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
        "MonthlyCharges": 89.50,
        "TotalCharges": 1074.00,
    }


@pytest.mark.django_db
def test_model_bundle_can_be_loaded():
    bundle = load_model_bundle()

    assert "model" in bundle
    assert "threshold" in bundle
    assert "model_name" in bundle
    assert "version" in bundle


@pytest.mark.django_db
def test_model_info():
    info = get_model_info()

    assert info["model_name"]
    assert info["version"]

    assert (
        0
        < info["threshold"]
        < 1
    )


def test_prepare_features(
    sample_customer,
):
    dataframe = pd.DataFrame(
        [sample_customer]
    )

    result = prepare_features(
        dataframe
    )

    assert result.shape == (
        1,
        22,
    )

    assert list(
        result.columns
    ) == FINAL_MODEL_COLUMNS

    assert (
        result.iloc[0][
            "TenureGroup"
        ]
        == "7-12 months"
    )

    assert (
        result.iloc[0][
            "AutomaticPayment"
        ]
        == 0
    )


def test_missing_column_raises_error(
    sample_customer,
):
    sample_customer.pop(
        "Contract"
    )

    dataframe = pd.DataFrame(
        [sample_customer]
    )

    with pytest.raises(
        InvalidPredictionInputError
    ):
        prepare_features(
            dataframe
        )


@pytest.mark.django_db
def test_predict_churn(
    sample_customer,
):
    result = predict_churn(
        sample_customer
    )

    assert result[
        "prediction"
    ] in {0, 1}

    assert result[
        "prediction_label"
    ] in {
        "Churn",
        "No Churn",
    }

    assert (
        0
        <= result[
            "churn_probability"
        ]
        <= 1
    )

    assert (
        0
        <= result[
            "churn_probability_percent"
        ]
        <= 100
    )

    assert (
        0
        < result[
            "threshold"
        ]
        < 1
    )

    assert result[
        "model_name"
    ]

    assert result[
        "model_version"
    ]