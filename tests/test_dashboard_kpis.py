import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


# ============================================================
# UTILISATEUR
# ============================================================


@pytest.fixture
def kpi_user(
    db,
):
    return (
        User.objects.create_user(
            email="dashboard-kpi@test.com",
            password="StrongPass123!",
        )
    )


# ============================================================
# CLIENT AUTHENTIFIÉ
# ============================================================


@pytest.fixture
def kpi_client(
    client,
    kpi_user,
):
    client.force_login(
        kpi_user
    )

    return client


# ============================================================
# HELPER PRÉDICTION
# ============================================================


def create_prediction(
    *,
    user,
    probability,
    prediction,
    risk_level,
    batch=None,
):
    return (
        Prediction.objects.create(
            user=user,
            batch=batch,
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
            model_name="Test Model",
            model_version="1.0.0",
        )
    )


# ============================================================
# HELPER BATCH
# ============================================================


def create_batch(
    *,
    user,
):
    return (
        PredictionBatch.objects.create(
            user=user,
            original_filename=(
                "clients.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_COMPLETED
            ),
            total_rows=1,
            successful_rows=1,
            failed_rows=0,
            churn_count=1,
            no_churn_count=0,
        )
    )


# ============================================================
# TAUX NO CHURN
# ============================================================


@pytest.mark.django_db
def test_dashboard_calculates_no_churn_rate(
    kpi_client,
    kpi_user,
):
    create_prediction(
        user=kpi_user,
        probability=0.80,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=kpi_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    response = (
        kpi_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    assert (
        response.context[
            "churn_rate"
        ]
        == 50.0
    )

    assert (
        response.context[
            "no_churn_rate"
        ]
        == 50.0
    )


# ============================================================
# PART DES SOURCES
# ============================================================


@pytest.mark.django_db
def test_dashboard_calculates_source_percentages(
    kpi_client,
    kpi_user,
):
    batch = (
        create_batch(
            user=kpi_user
        )
    )

    create_prediction(
        user=kpi_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=kpi_user,
        probability=0.80,
        prediction=1,
        risk_level="high",
        batch=batch,
    )

    response = (
        kpi_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    assert (
        response.context[
            "individual_prediction_percent"
        ]
        == 50.0
    )

    assert (
        response.context[
            "batch_prediction_percent"
        ]
        == 50.0
    )


# ============================================================
# POURCENTAGES SUR DASHBOARD VIDE
# ============================================================


@pytest.mark.django_db
def test_dashboard_empty_kpis_are_safe(
    kpi_client,
):
    response = (
        kpi_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    assert (
        response.context[
            "total_predictions"
        ]
        == 0
    )

    assert (
        response.context[
            "churn_rate"
        ]
        == 0.0
    )

    assert (
        response.context[
            "no_churn_rate"
        ]
        == 0.0
    )

    assert (
        response.context[
            "individual_prediction_percent"
        ]
        == 0.0
    )

    assert (
        response.context[
            "batch_prediction_percent"
        ]
        == 0.0
    )


# ============================================================
# FILTRE SOURCE
# ============================================================


@pytest.mark.django_db
def test_source_filter_updates_kpi_percentages(
    kpi_client,
    kpi_user,
):
    batch = (
        create_batch(
            user=kpi_user
        )
    )

    create_prediction(
        user=kpi_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=kpi_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
        batch=batch,
    )

    response = (
        kpi_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "source": "manual",
            },
        )
    )

    assert (
        response.context[
            "total_predictions"
        ]
        == 1
    )

    assert (
        response.context[
            "individual_prediction_percent"
        ]
        == 100.0
    )

    assert (
        response.context[
            "batch_prediction_percent"
        ]
        == 0.0
    )


# ============================================================
# KPI VISIBLES DANS LE HTML
# ============================================================


@pytest.mark.django_db
def test_dashboard_displays_enriched_kpis(
    kpi_client,
    kpi_user,
):
    create_prediction(
        user=kpi_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        kpi_client.get(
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
        "INDICATEURS CLÉS"
        in content
    )

    assert (
        "Prédictions analysées"
        in content
    )

    assert (
        "Départs probables"
        in content
    )

    assert (
        "Risque élevé"
        in content
    )

    assert (
        "Probabilité moyenne"
        in content
    )