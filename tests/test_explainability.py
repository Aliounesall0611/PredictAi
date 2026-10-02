import json

import pytest

from apps.ml_engine.exceptions import (
    InvalidPredictionInputError,
)
from apps.ml_engine.explainability import (
    DIRECTION_DECREASE,
    DIRECTION_INCREASE,
    DIRECTION_NEUTRAL,
    explain_churn_prediction,
)
from apps.ml_engine.features import (
    FINAL_MODEL_COLUMNS,
)


# ============================================================
# CLIENT DE TEST
# ============================================================


VALID_CUSTOMER = {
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


# ============================================================
# STRUCTURE GÉNÉRALE
# ============================================================


def test_explanation_returns_expected_structure():
    result = (
        explain_churn_prediction(
            VALID_CUSTOMER
        )
    )

    assert (
        result[
            "method"
        ]
        == "SHAP TreeExplainer"
    )

    assert (
        result[
            "model_name"
        ]
    )

    assert (
        result[
            "model_version"
        ]
        == "1.0.0"
    )

    assert (
        result[
            "feature_count"
        ]
        == 22
    )

    assert (
        result[
            "transformed_feature_count"
        ]
        == 53
    )

    assert (
        len(
            result[
                "factors"
            ]
        )
        == 22
    )

    assert (
        len(
            result[
                "top_factors"
            ]
        )
        == 5
    )


# ============================================================
# LES 22 FEATURES SONT PRÉSENTES
# ============================================================


def test_all_business_features_are_explained():
    result = (
        explain_churn_prediction(
            VALID_CUSTOMER
        )
    )

    explained_features = {
        factor[
            "feature"
        ]
        for factor
        in result[
            "factors"
        ]
    }

    assert (
        explained_features
        == set(
            FINAL_MODEL_COLUMNS
        )
    )


# ============================================================
# TRI PAR IMPORTANCE
# ============================================================


def test_factors_are_sorted_by_absolute_shap_value():
    result = (
        explain_churn_prediction(
            VALID_CUSTOMER
        )
    )

    absolute_values = [
        factor[
            "absolute_shap_value"
        ]
        for factor
        in result[
            "factors"
        ]
    ]

    assert (
        absolute_values
        == sorted(
            absolute_values,
            reverse=True,
        )
    )


# ============================================================
# DIRECTION
# ============================================================


def test_factor_direction_matches_shap_sign():
    result = (
        explain_churn_prediction(
            VALID_CUSTOMER
        )
    )

    for factor in result[
        "factors"
    ]:
        shap_value = (
            factor[
                "shap_value"
            ]
        )

        direction = (
            factor[
                "direction"
            ]
        )

        if shap_value > 0:
            assert (
                direction
                == DIRECTION_INCREASE
            )

        elif shap_value < 0:
            assert (
                direction
                == DIRECTION_DECREASE
            )

        else:
            assert (
                direction
                == DIRECTION_NEUTRAL
            )


# ============================================================
# SHAP RECONSTRUIT LA PROBABILITÉ
# ============================================================


def test_shap_reconstructs_model_probability():
    result = (
        explain_churn_prediction(
            VALID_CUSTOMER
        )
    )

    model_probability = (
        result[
            "churn_probability"
        ]
    )

    reconstructed = (
        result[
            "reconstructed_probability"
        ]
    )

    assert (
        reconstructed
        == pytest.approx(
            model_probability,
            abs=1e-4,
        )
    )


# ============================================================
# VALEURS MÉTIER
# ============================================================


def test_business_values_are_human_readable():
    result = (
        explain_churn_prediction(
            VALID_CUSTOMER
        )
    )

    factors_by_feature = {
        factor[
            "feature"
        ]: factor
        for factor
        in result[
            "factors"
        ]
    }

    assert (
        factors_by_feature[
            "Contract"
        ][
            "value"
        ]
        == "Mensuel"
    )

    assert (
        factors_by_feature[
            "tenure"
        ][
            "value"
        ]
        == "12 mois"
    )

    assert (
        factors_by_feature[
            "AutomaticPayment"
        ][
            "value"
        ]
        == "Non"
    )

    assert (
        factors_by_feature[
            "TenureGroup"
        ][
            "value"
        ]
        == "7 à 12 mois"
    )


# ============================================================
# JSON
# ============================================================


def test_explanation_is_json_serializable():
    result = (
        explain_churn_prediction(
            VALID_CUSTOMER
        )
    )

    serialized = json.dumps(
        result,
        ensure_ascii=False,
    )

    assert serialized

    assert (
        "SHAP TreeExplainer"
        in serialized
    )


# ============================================================
# TOP N
# ============================================================


def test_top_n_can_be_customized():
    result = (
        explain_churn_prediction(
            VALID_CUSTOMER,
            top_n=3,
        )
    )

    assert (
        len(
            result[
                "top_factors"
            ]
        )
        == 3
    )


def test_top_n_cannot_be_zero():
    with pytest.raises(
        InvalidPredictionInputError
    ):
        explain_churn_prediction(
            VALID_CUSTOMER,
            top_n=0,
        )


# ============================================================
# ENTRÉE INVALIDE
# ============================================================


def test_explanation_rejects_non_dictionary():
    with pytest.raises(
        InvalidPredictionInputError
    ):
        explain_churn_prediction(
            "client invalide"
        )


def test_explanation_rejects_missing_columns():
    invalid_customer = (
        VALID_CUSTOMER.copy()
    )

    invalid_customer.pop(
        "Contract"
    )

    with pytest.raises(
        InvalidPredictionInputError
    ):
        explain_churn_prediction(
            invalid_customer
        )