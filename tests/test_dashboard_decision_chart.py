import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.models import (
    Prediction,
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def decision_user(
    db,
):
    return (
        User.objects.create_user(
            email=(
                "dashboard-decision@test.com"
            ),
            password=(
                "StrongPass123!"
            ),
        )
    )


@pytest.fixture
def decision_client(
    client,
    decision_user,
):
    client.force_login(
        decision_user
    )

    return client


# ============================================================
# HELPER
# ============================================================


def create_prediction(
    *,
    user,
    probability,
    prediction,
    risk_level,
):
    return (
        Prediction.objects.create(
            user=user,

            input_data={
                "gender": "Female",
            },

            prediction=prediction,

            prediction_label=(
                "Churn"
                if prediction == 1
                else "No Churn"
            ),

            churn_probability=(
                probability
            ),

            risk_level=(
                risk_level
            ),

            threshold=0.30,

            model_name=(
                "Test Model"
            ),

            model_version=(
                "1.0.0"
            ),
        )
    )


# ============================================================
# DONNÉES DU GRAPHIQUE
# ============================================================


@pytest.mark.django_db
def test_dashboard_decision_chart_data(
    decision_client,
    decision_user,
):
    create_prediction(
        user=decision_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=decision_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=decision_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    response = (
        decision_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    chart = (
        response.context[
            "prediction_decision_chart"
        ]
    )

    assert (
        chart[
            "labels"
        ]
        == [
            "Départ probable",
            "Pas de départ probable",
        ]
    )

    assert (
        chart[
            "values"
        ]
        == [
            1,
            2,
        ]
    )


# ============================================================
# GRAPHIQUE VIDE
# ============================================================


@pytest.mark.django_db
def test_dashboard_decision_chart_supports_empty_dataset(
    decision_client,
):
    response = (
        decision_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    chart = (
        response.context[
            "prediction_decision_chart"
        ]
    )

    assert (
        chart[
            "values"
        ]
        == [
            0,
            0,
        ]
    )


# ============================================================
# LE FILTRE RISQUE EST RESPECTÉ
# ============================================================


@pytest.mark.django_db
def test_dashboard_decision_chart_respects_risk_filter(
    decision_client,
    decision_user,
):
    create_prediction(
        user=decision_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=decision_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    response = (
        decision_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "risk": "high",
            },
        )
    )

    chart = (
        response.context[
            "prediction_decision_chart"
        ]
    )

    assert (
        chart[
            "values"
        ]
        == [
            1,
            0,
        ]
    )


# ============================================================
# HTML
# ============================================================


@pytest.mark.django_db
def test_dashboard_renders_decision_chart_container(
    decision_client,
    decision_user,
):
    create_prediction(
        user=decision_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        decision_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        'id="predictionDecisionChart"'
        in content
    )

    assert (
        "prediction-decision-chart-data"
        in content
    )

    assert (
        "Résultat des prédictions"
        in content
    )


# ============================================================
# ACCESSIBILITÉ
# ============================================================


@pytest.mark.django_db
def test_dashboard_decision_chart_has_accessible_label(
    decision_client,
    decision_user,
):
    create_prediction(
        user=decision_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        decision_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        'role="img"'
        in content
    )

    assert (
        "Répartition entre les départs"
        in content
    )