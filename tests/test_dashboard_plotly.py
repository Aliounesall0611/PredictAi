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


DASHBOARD_TEMPLATE = (
    Path(
        settings.BASE_DIR
    )
    / "templates"
    / "dashboard"
    / "dashboard.html"
)

DASHBOARD_JS = (
    Path(
        settings.BASE_DIR
    )
    / "static"
    / "js"
    / "dashboard.js"
)


# ============================================================
# UTILITAIRES
# ============================================================


def read_file(
    path: Path,
) -> str:
    return path.read_text(
        encoding="utf-8"
    )


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def plotly_user(
    db,
):
    return (
        User.objects.create_user(
            email=(
                "dashboard-plotly@test.com"
            ),
            password=(
                "StrongPass123!"
            ),
        )
    )


@pytest.fixture
def plotly_client(
    client,
    plotly_user,
):
    client.force_login(
        plotly_user
    )

    return client


# ============================================================
# HELPER PRÉDICTION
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

            churn_probability=0.85,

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
# PLOTLY EST CHARGÉ
# ============================================================


def test_dashboard_template_loads_plotly():
    template = read_file(
        DASHBOARD_TEMPLATE
    )

    assert (
        "cdn.plot.ly"
        in template
    )

    assert (
        "plotly-"
        in template.lower()
    )


# ============================================================
# CHART.JS A ÉTÉ RETIRÉ
# ============================================================


def test_dashboard_template_no_longer_loads_chartjs():
    template = (
        read_file(
            DASHBOARD_TEMPLATE
        )
        .lower()
    )

    assert (
        "chart.umd.min.js"
        not in template
    )

    assert (
        "cdn.jsdelivr.net/npm/chart.js"
        not in template
    )


# ============================================================
# LE JS UTILISE PLOTLY
# ============================================================


def test_dashboard_javascript_uses_plotly():
    javascript = (
        read_file(
            DASHBOARD_JS
        )
    )

    assert (
        "Plotly.newPlot"
        in javascript
    )

    assert (
        "new Chart("
        not in javascript
    )


# ============================================================
# DONNÉES JSON CONSERVÉES
# ============================================================


def test_dashboard_keeps_json_script_payloads():
    template = (
        read_file(
            DASHBOARD_TEMPLATE
        )
    )

    expected_ids = [
        "risk-chart-data",
        "activity-chart-data",
        (
            "prediction-source-"
            "chart-data"
        ),
        "batch-status-chart-data",
    ]

    for element_id in expected_ids:
        assert (
            element_id
            in template
        )


# ============================================================
# CONTENEURS PLOTLY
# ============================================================


def test_dashboard_contains_plotly_containers():
    template = (
        read_file(
            DASHBOARD_TEMPLATE
        )
    )

    expected_ids = [
        'id="riskChart"',
        'id="activityChart"',
        (
            'id="'
            'predictionSourceChart'
            '"'
        ),
        'id="batchStatusChart"',
    ]

    for element_id in expected_ids:
        assert (
            element_id
            in template
        )


# ============================================================
# ACCESSIBILITÉ DES CONTENEURS
# ============================================================


def test_dashboard_plotly_containers_have_accessibility_roles():
    template = (
        read_file(
            DASHBOARD_TEMPLATE
        )
    )

    assert (
        'role="img"'
        in template
    )

    assert (
        'aria-label="'
        in template
    )


# ============================================================
# PAGE RENDUE
# ============================================================


@pytest.mark.django_db
def test_dashboard_renders_plotly_visualizations(
    plotly_client,
    plotly_user,
):
    create_prediction(
        user=plotly_user
    )

    response = (
        plotly_client.get(
            reverse(
                "dashboard:dashboard"
            )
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
        'id="riskChart"'
        in content
    )

    assert (
        'id="activityChart"'
        in content
    )

    assert (
        "cdn.plot.ly"
        in content
    )