import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.models import Prediction


# ============================================================
# EXPLICATION SHAP DE TEST
# ============================================================


TEST_EXPLANATION = {
    "schema_version": 1,
    "method": "SHAP TreeExplainer",
    "model_name": "Test Model",
    "model_version": "1.0.0",
    "prediction": 1,
    "prediction_label": "Churn",
    "churn_probability": 0.75,
    "churn_probability_percent": 75.0,
    "threshold": 0.45,
    "base_value": -1.0,
    "raw_model_output": 1.1,
    "reconstructed_probability": 0.75,
    "reconstructed_probability_percent": 75.0,
    "feature_count": 22,
    "transformed_feature_count": 53,
    "top_factors": [
        {
            "feature": "Contract",
            "label": "Type de contrat",
            "description": (
                "Type d'engagement contractuel "
                "du client."
            ),
            "raw_value": "Month-to-month",
            "value": "Mensuel",
            "shap_value": 0.65,
            "absolute_shap_value": 0.65,
            "contribution_share_percent": 31.5,
            "direction": "increase",
            "direction_label": (
                "Augmente le risque"
            ),
            "importance": "high",
            "importance_label": (
                "Influence forte"
            ),
            "is_engineered": False,
        },
        {
            "feature": "tenure",
            "label": "Ancienneté du client",
            "description": (
                "Durée depuis laquelle le "
                "client utilise les services."
            ),
            "raw_value": 12,
            "value": "12 mois",
            "shap_value": 0.42,
            "absolute_shap_value": 0.42,
            "contribution_share_percent": 20.2,
            "direction": "increase",
            "direction_label": (
                "Augmente le risque"
            ),
            "importance": "medium",
            "importance_label": (
                "Influence modérée"
            ),
            "is_engineered": False,
        },
        {
            "feature": "MonthlyCharges",
            "label": "Frais mensuels",
            "description": (
                "Montant facturé chaque mois "
                "au client."
            ),
            "raw_value": 89.50,
            "value": "89,50",
            "shap_value": 0.31,
            "absolute_shap_value": 0.31,
            "contribution_share_percent": 14.8,
            "direction": "increase",
            "direction_label": (
                "Augmente le risque"
            ),
            "importance": "medium",
            "importance_label": (
                "Influence modérée"
            ),
            "is_engineered": False,
        },
        {
            "feature": "OnlineSecurity",
            "label": "Sécurité en ligne",
            "description": (
                "Présence ou absence du service "
                "de sécurité en ligne."
            ),
            "raw_value": "No",
            "value": "Non",
            "shap_value": 0.17,
            "absolute_shap_value": 0.17,
            "contribution_share_percent": 8.4,
            "direction": "increase",
            "direction_label": (
                "Augmente le risque"
            ),
            "importance": "low",
            "importance_label": (
                "Influence faible"
            ),
            "is_engineered": False,
        },
        {
            "feature": "MultipleLines",
            "label": (
                "Lignes téléphoniques multiples"
            ),
            "description": (
                "Utilisation éventuelle de "
                "plusieurs lignes téléphoniques."
            ),
            "raw_value": "No",
            "value": "Non",
            "shap_value": -0.13,
            "absolute_shap_value": 0.13,
            "contribution_share_percent": 6.1,
            "direction": "decrease",
            "direction_label": (
                "Réduit le risque"
            ),
            "importance": "low",
            "importance_label": (
                "Influence faible"
            ),
            "is_engineered": False,
        },
    ],
    "factors": [],
}


# ============================================================
# FACTORY
# ============================================================


def create_prediction(
    user,
    probability=0.75,
    explanation=None,
):
    prediction_value = (
        1
        if probability >= 0.50
        else 0
    )

    if probability < 0.30:
        risk_level = "low"

    elif probability < 0.60:
        risk_level = "medium"

    else:
        risk_level = "high"

    return Prediction.objects.create(
        user=user,
        input_data={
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
            "MonthlyCharges": 89.50,
            "TotalCharges": 1074.00,
        },
        explanation=(
            explanation
            if explanation is not None
            else {}
        ),
        prediction=prediction_value,
        prediction_label=(
            "Churn"
            if prediction_value == 1
            else "No Churn"
        ),
        churn_probability=probability,
        risk_level=risk_level,
        threshold=0.45,
        model_name="Test Model",
        model_version="1.0.0",
    )


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="history@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def other_user(db):
    return User.objects.create_user(
        email="other@test.com",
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
def test_history_requires_login(
    client,
):
    response = client.get(
        reverse(
            "predictions:history"
        )
    )

    assert (
        response.status_code
        == 302
    )


# ============================================================
# PAGE HISTORIQUE
# ============================================================


@pytest.mark.django_db
def test_history_page_loads(
    authenticated_client,
):
    response = authenticated_client.get(
        reverse(
            "predictions:history"
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        "predictions/history.html"
        in [
            template.name
            for template
            in response.templates
        ]
    )


@pytest.mark.django_db
def test_history_only_contains_current_user_predictions(
    authenticated_client,
    user,
    other_user,
):
    own_prediction = create_prediction(
        user
    )

    create_prediction(
        other_user
    )

    response = authenticated_client.get(
        reverse(
            "predictions:history"
        )
    )

    predictions = list(
        response.context[
            "page_obj"
        ].object_list
    )

    assert (
        own_prediction
        in predictions
    )

    assert all(
        prediction.user == user
        for prediction in predictions
    )


# ============================================================
# DÉTAIL
# ============================================================


@pytest.mark.django_db
def test_prediction_detail_loads_for_owner(
    authenticated_client,
    user,
):
    prediction = create_prediction(
        user
    )

    response = authenticated_client.get(
        reverse(
            "predictions:detail",
            args=[
                prediction.pk,
            ],
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        response.context[
            "prediction"
        ]
        == prediction
    )


@pytest.mark.django_db
def test_prediction_detail_is_hidden_from_other_users(
    authenticated_client,
    other_user,
):
    prediction = create_prediction(
        other_user
    )

    response = authenticated_client.get(
        reverse(
            "predictions:detail",
            args=[
                prediction.pk,
            ],
        )
    )

    assert (
        response.status_code
        == 404
    )


# ============================================================
# EXPLICATION SHAP
# ============================================================


@pytest.mark.django_db
def test_prediction_detail_displays_shap_explanation(
    authenticated_client,
    user,
):
    prediction = create_prediction(
        user,
        explanation=TEST_EXPLANATION,
    )

    response = authenticated_client.get(
        reverse(
            "predictions:detail",
            args=[
                prediction.pk,
            ],
        )
    )

    assert (
        response.status_code
        == 200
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
        "Type de contrat"
        in content
    )

    assert (
        "Mensuel"
        in content
    )

    assert (
        "Ancienneté du client"
        in content
    )

    assert (
        "12 mois"
        in content
    )

    assert (
        "Frais mensuels"
        in content
    )

    assert (
        "Sécurité en ligne"
        in content
    )

    assert (
        "Lignes téléphoniques multiples"
        in content
    )


@pytest.mark.django_db
def test_prediction_detail_displays_influence_directions(
    authenticated_client,
    user,
):
    prediction = create_prediction(
        user,
        explanation=TEST_EXPLANATION,
    )

    response = authenticated_client.get(
        reverse(
            "predictions:detail",
            args=[
                prediction.pk,
            ],
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Augmente le risque"
        in content
    )

    assert (
        "Réduit le risque"
        in content
    )


@pytest.mark.django_db
def test_prediction_detail_displays_influence_levels(
    authenticated_client,
    user,
):
    prediction = create_prediction(
        user,
        explanation=TEST_EXPLANATION,
    )

    response = authenticated_client.get(
        reverse(
            "predictions:detail",
            args=[
                prediction.pk,
            ],
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Influence forte"
        in content
    )

    assert (
        "Influence modérée"
        in content
    )

    assert (
        "Influence faible"
        in content
    )


@pytest.mark.django_db
def test_prediction_detail_displays_relative_influence(
    authenticated_client,
    user,
):
    prediction = create_prediction(
        user,
        explanation=TEST_EXPLANATION,
    )

    response = authenticated_client.get(
        reverse(
            "predictions:detail",
            args=[
                prediction.pk,
            ],
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Influence relative"
        in content
    )


# ============================================================
# ANCIENNES PRÉDICTIONS
# ============================================================


@pytest.mark.django_db
def test_prediction_detail_supports_legacy_prediction_without_explanation(
    authenticated_client,
    user,
):
    prediction = create_prediction(
        user,
        explanation={},
    )

    response = authenticated_client.get(
        reverse(
            "predictions:detail",
            args=[
                prediction.pk,
            ],
        )
    )

    assert (
        response.status_code
        == 200
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Explication non disponible"
        in content
    )


# ============================================================
# SÉCURITÉ
# ============================================================


@pytest.mark.django_db
def test_other_user_cannot_access_shap_explanation(
    authenticated_client,
    other_user,
):
    prediction = create_prediction(
        other_user,
        explanation=TEST_EXPLANATION,
    )

    response = authenticated_client.get(
        reverse(
            "predictions:detail",
            args=[
                prediction.pk,
            ],
        )
    )

    assert (
        response.status_code
        == 404
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Type de contrat"
        not in content
    )