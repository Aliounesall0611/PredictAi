import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def source_analysis_user(
    db,
):
    return (
        User.objects.create_user(
            email=(
                "source-analysis@test.com"
            ),
            password=(
                "StrongPass123!"
            ),
        )
    )


@pytest.fixture
def source_analysis_client(
    client,
    source_analysis_user,
):
    client.force_login(
        source_analysis_user
    )

    return client


# ============================================================
# HELPERS
# ============================================================


def create_batch(
    *,
    user,
):
    return (
        PredictionBatch.objects.create(
            user=user,
            original_filename=(
                "source-analysis.csv"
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
            model_name=(
                "Test Model"
            ),
            model_version=(
                "1.0.0"
            ),
        )
    )


# ============================================================
# STATISTIQUES MANUELLES
# ============================================================


@pytest.mark.django_db
def test_source_analysis_manual_statistics(
    source_analysis_client,
    source_analysis_user,
):
    create_prediction(
        user=source_analysis_user,
        probability=0.80,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=source_analysis_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    response = (
        source_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    manual = (
        response.context[
            "source_analysis"
        ][
            "manual"
        ]
    )

    assert (
        manual[
            "total"
        ]
        == 2
    )

    assert (
        manual[
            "churn_count"
        ]
        == 1
    )

    assert (
        manual[
            "churn_rate"
        ]
        == 50.0
    )

    assert (
        manual[
            "average_probability_percent"
        ]
        == 50.0
    )

    assert (
        manual[
            "high_risk_count"
        ]
        == 1
    )

    assert (
        manual[
            "high_risk_percent"
        ]
        == 50.0
    )


# ============================================================
# STATISTIQUES CSV
# ============================================================


@pytest.mark.django_db
def test_source_analysis_batch_statistics(
    source_analysis_client,
    source_analysis_user,
):
    batch = (
        create_batch(
            user=source_analysis_user
        )
    )

    create_prediction(
        user=source_analysis_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=source_analysis_user,
        batch=batch,
        probability=0.70,
        prediction=1,
        risk_level="high",
    )

    response = (
        source_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    csv = (
        response.context[
            "source_analysis"
        ][
            "batch"
        ]
    )

    assert (
        csv[
            "total"
        ]
        == 2
    )

    assert (
        csv[
            "churn_count"
        ]
        == 2
    )

    assert (
        csv[
            "churn_rate"
        ]
        == 100.0
    )

    assert (
        csv[
            "average_probability_percent"
        ]
        == 80.0
    )

    assert (
        csv[
            "high_risk_percent"
        ]
        == 100.0
    )


# ============================================================
# COMPARAISON
# ============================================================


@pytest.mark.django_db
def test_source_analysis_calculates_gaps(
    source_analysis_client,
    source_analysis_user,
):
    batch = (
        create_batch(
            user=source_analysis_user
        )
    )

    # Manuel :
    # churn 1/2 = 50 %
    # moyenne = 50 %
    # high = 1/2 = 50 %

    create_prediction(
        user=source_analysis_user,
        probability=0.80,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=source_analysis_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    # CSV :
    # churn 2/2 = 100 %
    # moyenne = 80 %
    # high = 2/2 = 100 %

    create_prediction(
        user=source_analysis_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=source_analysis_user,
        batch=batch,
        probability=0.70,
        prediction=1,
        risk_level="high",
    )

    response = (
        source_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    analysis = (
        response.context[
            "source_analysis"
        ]
    )

    assert (
        analysis[
            "comparison_available"
        ]
        is True
    )

    assert (
        analysis[
            "churn_rate_gap"
        ]
        == 50.0
    )

    assert (
        analysis[
            "churn_rate_higher_source"
        ]
        == "batch"
    )

    assert (
        analysis[
            "average_probability_gap"
        ]
        == 30.0
    )

    assert (
        analysis[
            "probability_higher_source"
        ]
        == "batch"
    )

    assert (
        analysis[
            "high_risk_gap"
        ]
        == 50.0
    )


# ============================================================
# PART DE CHAQUE SOURCE
# ============================================================


@pytest.mark.django_db
def test_source_analysis_calculates_source_share(
    source_analysis_client,
    source_analysis_user,
):
    batch = (
        create_batch(
            user=source_analysis_user
        )
    )

    create_prediction(
        user=source_analysis_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=source_analysis_user,
        batch=batch,
        probability=0.80,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=source_analysis_user,
        batch=batch,
        probability=0.80,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=source_analysis_user,
        batch=batch,
        probability=0.80,
        prediction=1,
        risk_level="high",
    )

    response = (
        source_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    analysis = (
        response.context[
            "source_analysis"
        ]
    )

    assert (
        analysis[
            "manual"
        ][
            "share_percent"
        ]
        == 25.0
    )

    assert (
        analysis[
            "batch"
        ][
            "share_percent"
        ]
        == 75.0
    )


# ============================================================
# FILTRE SOURCE
# ============================================================


@pytest.mark.django_db
def test_source_analysis_respects_source_filter(
    source_analysis_client,
    source_analysis_user,
):
    batch = (
        create_batch(
            user=source_analysis_user
        )
    )

    create_prediction(
        user=source_analysis_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=source_analysis_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        source_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "source": "manual",
            },
        )
    )

    analysis = (
        response.context[
            "source_analysis"
        ]
    )

    assert (
        analysis[
            "manual"
        ][
            "total"
        ]
        == 1
    )

    assert (
        analysis[
            "batch"
        ][
            "total"
        ]
        == 0
    )

    assert (
        analysis[
            "comparison_available"
        ]
        is False
    )


# ============================================================
# DASHBOARD VIDE
# ============================================================


@pytest.mark.django_db
def test_source_analysis_supports_empty_dataset(
    source_analysis_client,
):
    response = (
        source_analysis_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    analysis = (
        response.context[
            "source_analysis"
        ]
    )

    assert (
        analysis[
            "manual"
        ][
            "total"
        ]
        == 0
    )

    assert (
        analysis[
            "batch"
        ][
            "total"
        ]
        == 0
    )

    assert (
        analysis[
            "comparison_available"
        ]
        is False
    )


# ============================================================
# RENDU HTML
# ============================================================


@pytest.mark.django_db
def test_dashboard_displays_source_analysis(
    source_analysis_client,
    source_analysis_user,
):
    batch = (
        create_batch(
            user=source_analysis_user
        )
    )

    create_prediction(
        user=source_analysis_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=source_analysis_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        source_analysis_client.get(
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
        "COMPARAISON DES SOURCES"
        in content
    )

    assert (
        "Manuel vs CSV"
        in content
    )

    assert (
        "Écarts observés"
        in content
    )

    assert (
        "Prédictions manuelles"
        in content
    )

    assert (
        "Imports CSV"
        in content
    )