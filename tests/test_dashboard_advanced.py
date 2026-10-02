from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.dashboard.services import (
    DashboardFilters,
    apply_prediction_filters,
    calculate_percentage,
    get_prediction_activity,
    get_recent_batches,
    get_recent_predictions,
    parse_dashboard_filters,
)
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def advanced_user(
    db,
):
    return User.objects.create_user(
        email="dashboard-advanced@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def advanced_other_user(
    db,
):
    return User.objects.create_user(
        email="dashboard-advanced-other@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def advanced_client(
    client,
    advanced_user,
):
    client.force_login(
        advanced_user
    )

    return client


# ============================================================
# HELPERS
# ============================================================


def create_prediction(
    *,
    user,
    probability,
    prediction,
    risk_level,
    batch=None,
    days_ago=0,
):
    item = Prediction.objects.create(
        user=user,
        batch=batch,
        input_data={
            "gender": "Female",
        },
        prediction=prediction,
        prediction_label=(
            "Churn"
            if prediction
            == Prediction.PREDICTION_CHURN
            else "No Churn"
        ),
        churn_probability=probability,
        risk_level=risk_level,
        threshold=0.30,
        model_name="Test Model",
        model_version="1.0.0",
    )

    if days_ago:
        created_at = (
            timezone.now()
            - timedelta(
                days=days_ago
            )
        )

        (
            Prediction.objects
            .filter(
                pk=item.pk
            )
            .update(
                created_at=created_at
            )
        )

        item.refresh_from_db()

    return item


def create_batch(
    *,
    user,
    filename="advanced.csv",
    status=None,
    total_rows=1,
    successful_rows=1,
    failed_rows=0,
    churn_count=0,
    no_churn_count=1,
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
            original_filename=filename,
            status=status,
            total_rows=total_rows,
            successful_rows=(
                successful_rows
            ),
            failed_rows=failed_rows,
            churn_count=churn_count,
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


# ============================================================
# CALCUL DES POURCENTAGES
# ============================================================


def test_calculate_percentage_handles_zero():
    assert (
        calculate_percentage(
            10,
            0,
        )
        == 0.0
    )


def test_calculate_percentage_handles_negative_total():
    assert (
        calculate_percentage(
            10,
            -1,
        )
        == 0.0
    )


def test_calculate_percentage_rounds_to_two_decimals():
    assert (
        calculate_percentage(
            1,
            3,
        )
        == 33.33
    )


# ============================================================
# NORMALISATION DES FILTRES
# ============================================================


def test_filters_normalize_case_and_whitespace():
    filters = (
        parse_dashboard_filters(
            {
                "period": " 30 ",
                "source": " BATCH ",
                "risk": " HIGH ",
            }
        )
    )

    assert (
        filters.period
        == "30"
    )

    assert (
        filters.source
        == "batch"
    )

    assert (
        filters.risk
        == "high"
    )


def test_empty_filter_values_use_defaults():
    filters = (
        parse_dashboard_filters(
            {
                "period": "",
                "source": "",
                "risk": "",
            }
        )
    )

    assert (
        filters.period
        == "7"
    )

    assert (
        filters.source
        == "all"
    )

    assert (
        filters.risk
        == "all"
    )


# ============================================================
# LIMITE DES SEPT JOURS
# ============================================================


@pytest.mark.django_db
def test_seven_day_filter_includes_six_days_ago_but_not_seven(
    advanced_user,
):
    included = create_prediction(
        user=advanced_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
        days_ago=6,
    )

    create_prediction(
        user=advanced_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
        days_ago=7,
    )

    predictions = (
        Prediction.objects
        .filter(
            user=advanced_user
        )
    )

    filters = DashboardFilters(
        period="7",
        source="all",
        risk="all",
    )

    filtered = (
        apply_prediction_filters(
            predictions=predictions,
            filters=filters,
        )
    )

    assert (
        filtered.count()
        == 1
    )

    assert (
        filtered.first().pk
        == included.pk
    )


# ============================================================
# FILTRES COMBINÉS
# ============================================================


@pytest.mark.django_db
def test_prediction_filters_can_combine_period_source_and_risk(
    advanced_user,
):
    batch = create_batch(
        user=advanced_user
    )

    expected = create_prediction(
        user=advanced_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=advanced_user,
        batch=batch,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=advanced_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    create_prediction(
        user=advanced_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
        days_ago=40,
    )

    predictions = (
        Prediction.objects
        .filter(
            user=advanced_user
        )
    )

    filters = DashboardFilters(
        period="30",
        source="batch",
        risk="high",
    )

    filtered = (
        apply_prediction_filters(
            predictions=predictions,
            filters=filters,
        )
    )

    assert (
        filtered.count()
        == 1
    )

    assert (
        filtered.first().pk
        == expected.pk
    )


# ============================================================
# COHÉRENCE DES DONUTS
# ============================================================


@pytest.mark.django_db
def test_dashboard_chart_totals_are_consistent(
    advanced_client,
    advanced_user,
):
    batch = create_batch(
        user=advanced_user
    )

    create_prediction(
        user=advanced_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=advanced_user,
        batch=batch,
        probability=0.50,
        prediction=1,
        risk_level="medium",
    )

    create_prediction(
        user=advanced_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        advanced_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    total = (
        response.context[
            "total_predictions"
        ]
    )

    risk_chart = (
        response.context[
            "risk_chart"
        ]
    )

    decision_chart = (
        response.context[
            "prediction_decision_chart"
        ]
    )

    source_chart = (
        response.context[
            "prediction_source_chart"
        ]
    )

    assert (
        sum(
            risk_chart[
                "values"
            ]
        )
        == total
    )

    assert (
        sum(
            decision_chart[
                "values"
            ]
        )
        == total
    )

    assert (
        sum(
            source_chart[
                "values"
            ]
        )
        == total
    )


# ============================================================
# COHÉRENCE DES POURCENTAGES DE RISQUE
# ============================================================


@pytest.mark.django_db
def test_risk_percentages_sum_to_one_hundred(
    advanced_client,
    advanced_user,
):
    create_prediction(
        user=advanced_user,
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=advanced_user,
        probability=0.50,
        prediction=1,
        risk_level="medium",
    )

    create_prediction(
        user=advanced_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        advanced_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    total_percent = (
        response.context[
            "low_risk_percent"
        ]
        + response.context[
            "medium_risk_percent"
        ]
        + response.context[
            "high_risk_percent"
        ]
    )

    assert total_percent == pytest.approx(
        100.0,
        abs=0.02,
    )


# ============================================================
# ACTIVITÉ "TOUTE LA PÉRIODE"
# ============================================================


@pytest.mark.django_db
def test_all_period_activity_starts_from_oldest_prediction(
    advanced_user,
):
    create_prediction(
        user=advanced_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
        days_ago=5,
    )

    create_prediction(
        user=advanced_user,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    predictions = (
        Prediction.objects
        .filter(
            user=advanced_user
        )
    )

    filters = DashboardFilters(
        period="all",
        source="all",
        risk="all",
    )

    activity = (
        get_prediction_activity(
            predictions=predictions,
            filters=filters,
        )
    )

    assert (
        len(activity)
        >= 6
    )

    assert (
        activity[
            0
        ][
            "total"
        ]
        == 1
    )

    assert (
        activity[
            -1
        ][
            "total"
        ]
        == 1
    )


# ============================================================
# PÉRIODE BATCH ET PRÉDICTIONS ASSOCIÉES
# ============================================================


@pytest.mark.django_db
def test_batch_prediction_analysis_excludes_predictions_from_old_batches(
    advanced_client,
    advanced_user,
):
    recent_batch = create_batch(
        user=advanced_user,
        filename="recent.csv",
    )

    old_batch = create_batch(
        user=advanced_user,
        filename="old.csv",
        days_ago=40,
    )

    create_prediction(
        user=advanced_user,
        batch=recent_batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    # Cette prédiction est récente,
    # mais appartient à un lot vieux de 40 jours.
    # L'analyse Batch de la période doit l'exclure.
    create_prediction(
        user=advanced_user,
        batch=old_batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        advanced_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "period": "7",
            },
        )
    )

    analysis = (
        response.context[
            "batch_prediction_analysis"
        ]
    )

    assert (
        response.context[
            "total_batches"
        ]
        == 1
    )

    assert (
        analysis[
            "total_predictions"
        ]
        == 1
    )


# ============================================================
# ISOLATION UTILISATEUR POUR L'ANALYSE BATCH
# ============================================================


@pytest.mark.django_db
def test_batch_prediction_analysis_is_user_isolated(
    advanced_client,
    advanced_user,
    advanced_other_user,
):
    own_batch = create_batch(
        user=advanced_user,
        filename="mine.csv",
    )

    other_batch = create_batch(
        user=advanced_other_user,
        filename="other.csv",
    )

    create_prediction(
        user=advanced_user,
        batch=own_batch,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=advanced_other_user,
        batch=other_batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        advanced_client.get(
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
        == 1
    )

    assert (
        analysis[
            "low_risk_count"
        ]
        == 1
    )

    assert (
        analysis[
            "high_risk_count"
        ]
        == 0
    )


# ============================================================
# STATUTS BATCH
# ============================================================


@pytest.mark.django_db
def test_processing_batches_includes_pending_and_processing(
    advanced_client,
    advanced_user,
):
    create_batch(
        user=advanced_user,
        status=(
            PredictionBatch
            .STATUS_PENDING
        ),
    )

    create_batch(
        user=advanced_user,
        status=(
            PredictionBatch
            .STATUS_PROCESSING
        ),
    )

    create_batch(
        user=advanced_user,
        status=(
            PredictionBatch
            .STATUS_COMPLETED
        ),
    )

    response = (
        advanced_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    assert (
        response.context[
            "pending_batches"
        ]
        == 1
    )

    assert (
        response.context[
            "processing_batches_only"
        ]
        == 1
    )

    assert (
        response.context[
            "processing_batches"
        ]
        == 2
    )


# ============================================================
# LIMITES DES ÉLÉMENTS RÉCENTS
# ============================================================


@pytest.mark.django_db
def test_recent_predictions_reject_invalid_limit(
    advanced_user,
):
    predictions = (
        Prediction.objects
        .filter(
            user=advanced_user
        )
    )

    with pytest.raises(
        ValueError
    ):
        get_recent_predictions(
            predictions=predictions,
            limit=0,
        )


@pytest.mark.django_db
def test_recent_batches_reject_invalid_limit(
    advanced_user,
):
    batches = (
        PredictionBatch.objects
        .filter(
            user=advanced_user
        )
    )

    with pytest.raises(
        ValueError
    ):
        get_recent_batches(
            batches=batches,
            limit=0,
        )


# ============================================================
# ÉCHAPPEMENT HTML
# ============================================================


@pytest.mark.django_db
def test_dashboard_escapes_batch_filename(
    advanced_client,
    advanced_user,
):
    create_batch(
        user=advanced_user,
        filename=(
            "<script>alert('xss')</script>.csv"
        ),
    )

    response = (
        advanced_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "period": "all",
            },
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "<script>alert('xss')</script>.csv"
        not in content
    )

    assert (
        "&lt;script&gt;"
        in content
    )


# ============================================================
# ÉTAT VIDE AVEC TOUTE LA PÉRIODE
# ============================================================


@pytest.mark.django_db
def test_all_period_empty_dashboard_remains_safe(
    advanced_client,
):
    response = (
        advanced_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "period": "all",
            },
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        response.context[
            "total_predictions"
        ]
        == 0
    )

    assert (
        response.context[
            "total_batches"
        ]
        == 0
    )

    assert (
        response.context[
            "activity_chart"
        ][
            "totals"
        ]
        == [
            0
        ]
    )