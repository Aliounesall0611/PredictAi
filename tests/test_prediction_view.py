import pytest

from django.contrib.auth import (
    get_user_model,
)
from django.urls import reverse

from apps.predictions.models import (
    Prediction,
)


User = get_user_model()


# ============================================================
# DONNÉES VALIDES
# ============================================================


VALID_DATA = {
    "gender": "Female",
    "SeniorCitizen": "No",
    "Partner": "Yes",
    "Dependents": "No",
    "tenure": 12,
    "PhoneService": "Yes",
    "MultipleLines": "No",
    "InternetService": (
        "Fiber optic"
    ),
    "OnlineSecurity": "No",
    "OnlineBackup": "Yes",
    "DeviceProtection": "No",
    "TechSupport": "No",
    "StreamingTV": "Yes",
    "StreamingMovies": "Yes",
    "Contract": (
        "Month-to-month"
    ),
    "PaperlessBilling": "Yes",
    "PaymentMethod": (
        "Electronic check"
    ),
    "MonthlyCharges": "89.50",
    "TotalCharges": "1074.00",
}


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="predict@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def authenticated_client(
    client,
    user,
):
    client.force_login(
        user
    )

    return client


# ============================================================
# AUTHENTIFICATION
# ============================================================


@pytest.mark.django_db
def test_predict_page_requires_login(
    client,
):
    response = client.get(
        reverse(
            "predictions:predict"
        )
    )

    assert (
        response.status_code
        == 302
    )


# ============================================================
# GET
# ============================================================


@pytest.mark.django_db
def test_predict_page_loads(
    authenticated_client,
):
    response = (
        authenticated_client.get(
            reverse(
                "predictions:predict"
            )
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        "predictions/predict.html"
        in [
            template.name
            for template
            in response.templates
        ]
    )

    assert (
        response.context[
            "prediction_result"
        ]
        is None
    )

    assert (
        response.context[
            "prediction_explanation"
        ]
        is None
    )

    assert (
        response.context[
            "created_prediction"
        ]
        is None
    )


# ============================================================
# PRÉDICTION
# ============================================================


@pytest.mark.django_db
def test_prediction_post(
    authenticated_client,
):
    response = (
        authenticated_client.post(
            reverse(
                "predictions:predict"
            ),
            data=VALID_DATA,
        )
    )

    assert (
        response.status_code
        == 200
    )

    result = (
        response.context[
            "prediction_result"
        ]
    )

    assert (
        result
        is not None
    )

    assert (
        result[
            "prediction"
        ]
        in {
            0,
            1,
        }
    )

    assert (
        0
        <= result[
            "churn_probability"
        ]
        <= 1
    )

    assert (
        result[
            "risk_level"
        ]
        in {
            "low",
            "medium",
            "high",
        }
    )


# ============================================================
# EXPLICATION SHAP IMMÉDIATE
# ============================================================


@pytest.mark.django_db
def test_prediction_post_returns_shap_explanation(
    authenticated_client,
):
    response = (
        authenticated_client.post(
            reverse(
                "predictions:predict"
            ),
            data=VALID_DATA,
        )
    )

    assert (
        response.status_code
        == 200
    )

    explanation = (
        response.context[
            "prediction_explanation"
        ]
    )

    assert (
        explanation
        is not None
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
        len(
            explanation[
                "top_factors"
            ]
        )
        == 5
    )

    assert (
        len(
            explanation[
                "factors"
            ]
        )
        == 22
    )


# ============================================================
# AFFICHAGE HTML
# ============================================================


@pytest.mark.django_db
def test_prediction_post_displays_shap_explanation(
    authenticated_client,
):
    response = (
        authenticated_client.post(
            reverse(
                "predictions:predict"
            ),
            data=VALID_DATA,
        )
    )

    explanation = (
        response.context[
            "prediction_explanation"
        ]
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Pourquoi cette prédiction"
        in content
    )

    assert (
        "Influence relative"
        in content
    )

    # Chaque facteur principal renvoyé
    # par le vrai moteur doit apparaître
    # dans la page.

    for factor in (
        explanation[
            "top_factors"
        ]
    ):
        assert (
            factor["label"]
            in content
        )

        assert (
            str(
                factor["value"]
            )
            in content
        )

        assert (
            factor[
                "direction_label"
            ]
            in content
        )

        assert (
            factor[
                "importance_label"
            ]
            in content
        )


# ============================================================
# AUCUNE VALEUR SHAP TECHNIQUE EXPOSÉE
# ============================================================


@pytest.mark.django_db
def test_prediction_page_does_not_expose_raw_shap_fields(
    authenticated_client,
):
    response = (
        authenticated_client.post(
            reverse(
                "predictions:predict"
            ),
            data=VALID_DATA,
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "shap_value"
        not in content
    )

    assert (
        "absolute_shap_value"
        not in content
    )

    assert (
        "raw_model_output"
        not in content
    )

    assert (
        "base_value"
        not in content
    )


# ============================================================
# UNE SEULE PRÉDICTION ENREGISTRÉE
# ============================================================


@pytest.mark.django_db
def test_prediction_post_creates_only_one_prediction(
    authenticated_client,
    user,
):
    assert (
        Prediction.objects.filter(
            user=user
        ).count()
        == 0
    )

    response = (
        authenticated_client.post(
            reverse(
                "predictions:predict"
            ),
            data=VALID_DATA,
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        Prediction.objects.filter(
            user=user
        ).count()
        == 1
    )

    prediction = (
        Prediction.objects.get(
            user=user
        )
    )

    assert (
        prediction.has_explanation
        is True
    )

    assert (
        response.context[
            "created_prediction"
        ]
        == prediction
    )

    assert (
        response.context[
            "prediction_explanation"
        ]
        == prediction.explanation
    )


# ============================================================
# FORMULAIRE INVALIDE
# ============================================================


@pytest.mark.django_db
def test_invalid_prediction_does_not_display_explanation(
    authenticated_client,
    user,
):
    invalid_data = (
        VALID_DATA.copy()
    )

    # Le formulaire autorise au maximum
    # 72 mois d'ancienneté.
    invalid_data[
        "tenure"
    ] = 100

    response = (
        authenticated_client.post(
            reverse(
                "predictions:predict"
            ),
            data=invalid_data,
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        response.context[
            "prediction_result"
        ]
        is None
    )

    assert (
        response.context[
            "prediction_explanation"
        ]
        is None
    )

    assert (
        response.context[
            "created_prediction"
        ]
        is None
    )

    assert (
        Prediction.objects.filter(
            user=user
        ).count()
        == 0
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Pourquoi cette prédiction"
        not in content
    )