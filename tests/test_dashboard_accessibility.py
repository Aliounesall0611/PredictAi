from pathlib import Path

import pytest
from django.conf import settings
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.models import (
    Prediction,
)


# ============================================================
# CHEMINS
# ============================================================


DASHBOARD_JS = (
    Path(
        settings.BASE_DIR
    )
    / "static"
    / "js"
    / "dashboard.js"
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def accessibility_user(
    db,
):
    return (
        User.objects.create_user(
            email=(
                "dashboard-accessibility@test.com"
            ),
            password=(
                "StrongPass123!"
            ),
        )
    )


@pytest.fixture
def accessibility_client(
    client,
    accessibility_user,
):
    client.force_login(
        accessibility_user
    )

    return client


# ============================================================
# HELPER
# ============================================================


def create_prediction(
    *,
    user,
):
    return (
        Prediction.objects.create(
            user=user,
            input_data={
                "gender": "Female",
            },
            prediction=1,
            prediction_label=(
                "Churn"
            ),
            churn_probability=0.90,
            risk_level="high",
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
# DESCRIPTIONS DES GRAPHIQUES
# ============================================================


@pytest.mark.django_db
def test_dashboard_charts_have_accessible_descriptions(
    accessibility_client,
    accessibility_user,
):
    create_prediction(
        user=accessibility_user
    )

    response = (
        accessibility_client.get(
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

    expected_descriptions = [
        "riskChartDescription",
        (
            "predictionDecisionChart"
            "Description"
        ),
        "activityChartDescription",
        (
            "predictionSourceChart"
            "Description"
        ),
        "batchStatusChartDescription",
        "batchRiskChartDescription",
    ]

    for description_id in (
        expected_descriptions
    ):
        assert (
            f'id="{description_id}"'
            in content
        )


# ============================================================
# ARIA-DESCRIBEDBY
# ============================================================


@pytest.mark.django_db
def test_dashboard_charts_reference_descriptions(
    accessibility_client,
    accessibility_user,
):
    create_prediction(
        user=accessibility_user
    )

    response = (
        accessibility_client.get(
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
        'aria-describedby="riskChartDescription"'
        in content
    )

    assert (
        (
            'aria-describedby="'
            'activityChartDescription"'
        )
        in content
    )


# ============================================================
# TABLEAU DES DONNÉES TEMPORELLES
# ============================================================


@pytest.mark.django_db
def test_activity_chart_has_accessible_data_table(
    accessibility_client,
    accessibility_user,
):
    create_prediction(
        user=accessibility_user
    )

    response = (
        accessibility_client.get(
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
        "Voir les données du graphique"
        in content
    )

    assert (
        (
            "Données quotidiennes utilisées"
            in content
        )
    )

    assert (
        'scope="col"'
        in content
    )


# ============================================================
# RESPONSIVE PLOTLY
# ============================================================


def test_dashboard_javascript_uses_resize_observer():
    javascript = (
        DASHBOARD_JS.read_text(
            encoding="utf-8"
        )
    )

    assert (
        "ResizeObserver"
        in javascript
    )

    assert (
        "Plotly.Plots.resize"
        in javascript
    )

    assert (
        "orientationchange"
        in javascript
    )


# ============================================================
# CLASSE RESPONSIVE
# ============================================================


@pytest.mark.django_db
def test_dashboard_contains_responsive_chart_class(
    accessibility_client,
    accessibility_user,
):
    create_prediction(
        user=accessibility_user
    )

    response = (
        accessibility_client.get(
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
        "dashboard-plot"
        in content
    )

    assert (
        "dashboard-header-actions"
        in content
    )