from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def batch_analysis_user(
    db,
):
    return (
        User.objects.create_user(
            email=(
                "dashboard-batch-analysis@test.com"
            ),
            password=(
                "StrongPass123!"
            ),
        )
    )


@pytest.fixture
def batch_analysis_client(
    client,
    batch_analysis_user,
):
    client.force_login(
        batch_analysis_user
    )

    return client


# ============================================================
# HELPERS
# ============================================================


def create_batch(
    *,
    user,
    filename="batch.csv",
    status=None,
    total_rows=0,
    successful_rows=0,
    failed_rows=0,
    churn_count=0,
    no_churn_count=0,
    days_ago=0,
):
    if status is None:
        status = (
            PredictionBatch
            .STATUS_COMPLETED
        )

    batch = (
        PredictionBatch.objects.create(
            user=user,
            original_filename=(
                filename
            ),
            status=status,
            total_rows=(
                total_rows
            ),
            successful_rows=(
                successful_rows
            ),
            failed_rows=(
                failed_rows
            ),
            churn_count=(
                churn_count
            ),
            no_churn_count=(
                no_churn_count
            ),
        )
    )

    if days_ago:
        created_at = (
            timezone.now()
            - timedelta(
                days=days_ago
            )
        )

        (
            PredictionBatch.objects
            .filter(
                pk=batch.pk
            )
            .update(
                created_at=created_at
            )
        )

        batch.refresh_from_db()

    return batch


def create_prediction(
    *,
    user,
    batch,
    probability,
    prediction,
    risk_level,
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
            model_name=(
                "Test Model"
            ),
            model_version=(
                "1.0.0"
            ),
        )
    )


# ============================================================
# INDICATEURS OPÉRATIONNELS
# ============================================================


@pytest.mark.django_db
def test_batch_analysis_operational_rates(
    batch_analysis_client,
    batch_analysis_user,
):
    create_batch(
        user=batch_analysis_user,
        filename="completed.csv",
        status=(
            PredictionBatch
            .STATUS_COMPLETED
        ),
        total_rows=10,
        successful_rows=8,
        failed_rows=2,
        churn_count=3,
        no_churn_count=5,
    )

    create_batch(
        user=batch_analysis_user,
        filename="failed.csv",
        status=(
            PredictionBatch
            .STATUS_FAILED
        ),
        total_rows=5,
        successful_rows=0,
        failed_rows=5,
    )

    response = (
        batch_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    assert (
        response.context[
            "total_batches"
        ]
        == 2
    )

    assert (
        response.context[
            "batch_completion_rate"
        ]
        == 50.0
    )

    assert (
        response.context[
            "batch_failure_rate"
        ]
        == 50.0
    )

    assert (
        response.context[
            "batch_success_rate"
        ]
        == pytest.approx(
            53.33
        )
    )

    assert (
        response.context[
            "batch_row_error_rate"
        ]
        == pytest.approx(
            46.67
        )
    )


# ============================================================
# VOLUMÉTRIE
# ============================================================


@pytest.mark.django_db
def test_batch_analysis_volume_statistics(
    batch_analysis_client,
    batch_analysis_user,
):
    create_batch(
        user=batch_analysis_user,
        filename="small.csv",
        total_rows=10,
    )

    create_batch(
        user=batch_analysis_user,
        filename="large.csv",
        total_rows=30,
    )

    response = (
        batch_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    assert (
        response.context[
            "average_batch_rows"
        ]
        == 20.0
    )

    assert (
        response.context[
            "largest_batch_rows"
        ]
        == 30
    )


# ============================================================
# ANALYSE DES PRÉDICTIONS BATCH
# ============================================================


@pytest.mark.django_db
def test_batch_prediction_analysis(
    batch_analysis_client,
    batch_analysis_user,
):
    batch = (
        create_batch(
            user=batch_analysis_user,
            total_rows=3,
            successful_rows=3,
            churn_count=2,
            no_churn_count=1,
        )
    )

    create_prediction(
        user=batch_analysis_user,
        batch=batch,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=batch_analysis_user,
        batch=batch,
        probability=0.50,
        prediction=1,
        risk_level="medium",
    )

    create_prediction(
        user=batch_analysis_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        batch_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    analysis = (
        response.context[
            "batch_prediction_analysis"
        ]
    )

    assert (
        analysis[
            "total_predictions"
        ]
        == 3
    )

    assert (
        analysis[
            "churn_count"
        ]
        == 2
    )

    assert (
        analysis[
            "churn_rate"
        ]
        == pytest.approx(
            66.67
        )
    )

    assert (
        analysis[
            "average_probability_percent"
        ]
        == pytest.approx(
            53.33
        )
    )

    assert (
        analysis[
            "low_risk_count"
        ]
        == 1
    )

    assert (
        analysis[
            "medium_risk_count"
        ]
        == 1
    )

    assert (
        analysis[
            "high_risk_count"
        ]
        == 1
    )


# ============================================================
# GRAPHIQUE RISQUE BATCH
# ============================================================


@pytest.mark.django_db
def test_batch_risk_chart_data(
    batch_analysis_client,
    batch_analysis_user,
):
    batch = (
        create_batch(
            user=batch_analysis_user,
            total_rows=4,
            successful_rows=4,
        )
    )

    create_prediction(
        user=batch_analysis_user,
        batch=batch,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=batch_analysis_user,
        batch=batch,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=batch_analysis_user,
        batch=batch,
        probability=0.50,
        prediction=1,
        risk_level="medium",
    )

    create_prediction(
        user=batch_analysis_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        batch_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    chart = (
        response.context[
            "batch_risk_chart"
        ]
    )

    assert (
        chart[
            "labels"
        ]
        == [
            "Risque faible",
            "Risque modéré",
            "Risque élevé",
        ]
    )

    assert (
        chart[
            "values"
        ]
        == [
            2,
            1,
            1,
        ]
    )


# ============================================================
# FILTRE DE PÉRIODE
# ============================================================


@pytest.mark.django_db
def test_batch_analysis_respects_period_filter(
    batch_analysis_client,
    batch_analysis_user,
):
    create_batch(
        user=batch_analysis_user,
        filename="recent.csv",
        total_rows=10,
        successful_rows=10,
    )

    create_batch(
        user=batch_analysis_user,
        filename="old.csv",
        total_rows=30,
        successful_rows=30,
        days_ago=40,
    )

    response = (
        batch_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "period": "7",
            },
        )
    )

    assert (
        response.context[
            "total_batches"
        ]
        == 1
    )

    assert (
        response.context[
            "total_batch_rows"
        ]
        == 10
    )

    assert (
        response.context[
            "average_batch_rows"
        ]
        == 10.0
    )


# ============================================================
# DONNÉES VIDES
# ============================================================


@pytest.mark.django_db
def test_batch_analysis_empty_dataset_is_safe(
    batch_analysis_client,
):
    response = (
        batch_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    analysis = (
        response.context[
            "batch_prediction_analysis"
        ]
    )

    assert (
        response.context[
            "batch_completion_rate"
        ]
        == 0.0
    )

    assert (
        response.context[
            "batch_row_error_rate"
        ]
        == 0.0
    )

    assert (
        response.context[
            "average_batch_rows"
        ]
        == 0.0
    )

    assert (
        analysis[
            "total_predictions"
        ]
        == 0
    )


# ============================================================
# HTML
# ============================================================


@pytest.mark.django_db
def test_dashboard_displays_advanced_batch_analysis(
    batch_analysis_client,
    batch_analysis_user,
):
    batch = (
        create_batch(
            user=batch_analysis_user,
            total_rows=1,
            successful_rows=1,
        )
    )

    create_prediction(
        user=batch_analysis_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        batch_analysis_client.get(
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
        "ANALYSE BATCH"
        in content
    )

    assert (
        "Analyse opérationnelle des imports"
        in content
    )

    assert (
        'id="batchRiskChart"'
        in content
    )

    assert (
        "batch-risk-chart-data"
        in content
    )