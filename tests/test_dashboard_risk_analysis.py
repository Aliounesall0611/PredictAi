import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.models import (
    Prediction,
)


@pytest.fixture
def risk_analysis_user(
    db,
):
    return (
        User.objects.create_user(
            email=(
                "risk-analysis@test.com"
            ),
            password=(
                "StrongPass123!"
            ),
        )
    )


@pytest.fixture
def risk_analysis_client(
    client,
    risk_analysis_user,
):
    client.force_login(
        risk_analysis_user
    )

    return client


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


@pytest.mark.django_db
def test_risk_analysis_calculates_medium_or_high_share(
    risk_analysis_client,
    risk_analysis_user,
):
    create_prediction(
        user=risk_analysis_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=risk_analysis_user,
        probability=0.45,
        prediction=1,
        risk_level="medium",
    )

    create_prediction(
        user=risk_analysis_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=risk_analysis_user,
        probability=0.85,
        prediction=1,
        risk_level="high",
    )

    response = (
        risk_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    assert (
        response.context[
            "medium_or_high_risk_count"
        ]
        == 3
    )

    assert (
        response.context[
            "medium_or_high_risk_percent"
        ]
        == 75.0
    )


@pytest.mark.django_db
def test_risk_analysis_detects_dominant_level(
    risk_analysis_client,
    risk_analysis_user,
):
    create_prediction(
        user=risk_analysis_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=risk_analysis_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=risk_analysis_user,
        probability=0.85,
        prediction=1,
        risk_level="high",
    )

    response = (
        risk_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    dominant = (
        response.context[
            "dominant_risk"
        ]
    )

    assert (
        dominant[
            "key"
        ]
        == "high"
    )

    assert (
        dominant[
            "count"
        ]
        == 2
    )

    assert (
        dominant[
            "percent"
        ]
        == pytest.approx(
            66.67
        )
    )


@pytest.mark.django_db
def test_risk_analysis_supports_tie(
    risk_analysis_client,
    risk_analysis_user,
):
    create_prediction(
        user=risk_analysis_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=risk_analysis_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        risk_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    assert (
        response.context[
            "dominant_risk_is_tie"
        ]
        is True
    )

    assert (
        response.context[
            "dominant_risk"
        ][
            "key"
        ]
        == "tie"
    )


@pytest.mark.django_db
def test_risk_analysis_compares_high_and_low(
    risk_analysis_client,
    risk_analysis_user,
):
    create_prediction(
        user=risk_analysis_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=risk_analysis_user,
        probability=0.85,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=risk_analysis_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    response = (
        risk_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    assert (
        response.context[
            "high_low_comparison"
        ]
        == "high"
    )

    assert (
        response.context[
            "high_low_difference_abs"
        ]
        == 1
    )


@pytest.mark.django_db
def test_risk_analysis_respects_filters(
    risk_analysis_client,
    risk_analysis_user,
):
    create_prediction(
        user=risk_analysis_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=risk_analysis_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    response = (
        risk_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "risk": "high",
            },
        )
    )

    assert (
        response.context[
            "medium_or_high_risk_count"
        ]
        == 1
    )

    assert (
        response.context[
            "medium_or_high_risk_percent"
        ]
        == 100.0
    )

    assert (
        response.context[
            "dominant_risk"
        ][
            "key"
        ]
        == "high"
    )


@pytest.mark.django_db
def test_dashboard_displays_risk_analysis(
    risk_analysis_client,
    risk_analysis_user,
):
    create_prediction(
        user=risk_analysis_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        risk_analysis_client.get(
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
        "Lecture du profil de risque"
        in content
    )

    assert (
        "Risque modéré ou élevé"
        in content
    )

    assert (
        "Élevé vs faible"
        in content
    )