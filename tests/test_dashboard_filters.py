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
# UTILISATEUR
# ============================================================


@pytest.fixture
def dashboard_filter_user(
    db,
):
    return (
        User.objects.create_user(
            email=(
                "dashboard-filter@test.com"
            ),
            password=(
                "StrongPass123!"
            ),
        )
    )


# ============================================================
# CLIENT AUTHENTIFIÉ
# ============================================================


@pytest.fixture
def dashboard_filter_client(
    client,
    dashboard_filter_user,
):
    client.force_login(
        dashboard_filter_user
    )

    return client


# ============================================================
# CRÉATION D'UNE PRÉDICTION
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
    item = (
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
                created_at=(
                    created_at
                )
            )
        )

        item.refresh_from_db()

    return item


# ============================================================
# CRÉATION D'UN BATCH
# ============================================================


def create_batch(
    *,
    user,
    filename="clients.csv",
):
    return (
        PredictionBatch.objects.create(
            user=user,
            original_filename=(
                filename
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
# VALEURS PAR DÉFAUT
# ============================================================


@pytest.mark.django_db
def test_dashboard_uses_default_filters(
    dashboard_filter_client,
):
    response = (
        dashboard_filter_client.get(
            reverse(
                "dashboard:dashboard"
            )
        )
    )

    filters = (
        response.context[
            "dashboard_filters"
        ]
    )

    assert response.status_code == 200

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

    assert (
        response.context[
            "filters_active"
        ]
        is False
    )


# ============================================================
# FILTRE 7 JOURS
# ============================================================


@pytest.mark.django_db
def test_dashboard_period_filter_excludes_old_predictions(
    dashboard_filter_client,
    dashboard_filter_user,
):
    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.80,
        prediction=1,
        risk_level="high",
        days_ago=0,
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.80,
        prediction=1,
        risk_level="high",
        days_ago=20,
    )

    response = (
        dashboard_filter_client.get(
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
            "total_predictions"
        ]
        == 1
    )


# ============================================================
# FILTRE 30 JOURS
# ============================================================


@pytest.mark.django_db
def test_dashboard_period_30_days(
    dashboard_filter_client,
    dashboard_filter_user,
):
    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.20,
        prediction=0,
        risk_level="low",
        days_ago=20,
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.90,
        prediction=1,
        risk_level="high",
        days_ago=40,
    )

    response = (
        dashboard_filter_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "period": "30",
            },
        )
    )

    assert (
        response.context[
            "total_predictions"
        ]
        == 1
    )


# ============================================================
# TOUTE LA PÉRIODE
# ============================================================


@pytest.mark.django_db
def test_dashboard_all_period_includes_old_predictions(
    dashboard_filter_client,
    dashboard_filter_user,
):
    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.20,
        prediction=0,
        risk_level="low",
        days_ago=200,
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.90,
        prediction=1,
        risk_level="high",
        days_ago=0,
    )

    response = (
        dashboard_filter_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "period": "all",
            },
        )
    )

    assert (
        response.context[
            "total_predictions"
        ]
        == 2
    )


# ============================================================
# SOURCE MANUELLE
# ============================================================


@pytest.mark.django_db
def test_dashboard_manual_source_filter(
    dashboard_filter_client,
    dashboard_filter_user,
):
    batch = create_batch(
        user=(
            dashboard_filter_user
        )
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.90,
        prediction=1,
        risk_level="high",
        batch=batch,
    )

    response = (
        dashboard_filter_client.get(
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
            "individual_prediction_count"
        ]
        == 1
    )

    assert (
        response.context[
            "batch_prediction_count"
        ]
        == 0
    )


# ============================================================
# SOURCE CSV
# ============================================================


@pytest.mark.django_db
def test_dashboard_batch_source_filter(
    dashboard_filter_client,
    dashboard_filter_user,
):
    batch = create_batch(
        user=(
            dashboard_filter_user
        )
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.90,
        prediction=1,
        risk_level="high",
        batch=batch,
    )

    response = (
        dashboard_filter_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "source": "batch",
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
            "individual_prediction_count"
        ]
        == 0
    )

    assert (
        response.context[
            "batch_prediction_count"
        ]
        == 1
    )


# ============================================================
# RISQUE ÉLEVÉ
# ============================================================


@pytest.mark.django_db
def test_dashboard_high_risk_filter(
    dashboard_filter_client,
    dashboard_filter_user,
):
    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.10,
        prediction=0,
        risk_level="low",
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.50,
        prediction=1,
        risk_level="medium",
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    response = (
        dashboard_filter_client.get(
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
            "total_predictions"
        ]
        == 1
    )

    assert (
        response.context[
            "high_risk_count"
        ]
        == 1
    )

    assert (
        response.context[
            "low_risk_count"
        ]
        == 0
    )

    assert (
        response.context[
            "medium_risk_count"
        ]
        == 0
    )


# ============================================================
# COMBINAISON DE FILTRES
# ============================================================


@pytest.mark.django_db
def test_dashboard_can_combine_filters(
    dashboard_filter_client,
    dashboard_filter_user,
):
    batch = create_batch(
        user=(
            dashboard_filter_user
        )
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.90,
        prediction=1,
        risk_level="high",
        batch=batch,
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.20,
        prediction=0,
        risk_level="low",
        batch=batch,
    )

    create_prediction(
        user=(
            dashboard_filter_user
        ),
        probability=0.85,
        prediction=1,
        risk_level="high",
    )

    response = (
        dashboard_filter_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "period": "30",
                "source": "batch",
                "risk": "high",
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
            "churn_count"
        ]
        == 1
    )

    filters = (
        response.context[
            "dashboard_filters"
        ]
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

    assert (
        response.context[
            "filters_active"
        ]
        is True
    )


# ============================================================
# PARAMÈTRES INVALIDES
# ============================================================


@pytest.mark.django_db
def test_dashboard_invalid_filters_fall_back_to_defaults(
    dashboard_filter_client,
):
    response = (
        dashboard_filter_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "period": "999",
                "source": "invalid",
                "risk": "danger",
            },
        )
    )

    assert response.status_code == 200

    filters = (
        response.context[
            "dashboard_filters"
        ]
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
# LA COURBE SUIT LA PÉRIODE
# ============================================================


@pytest.mark.django_db
def test_activity_chart_uses_selected_period(
    dashboard_filter_client,
):
    response = (
        dashboard_filter_client.get(
            reverse(
                "dashboard:dashboard"
            ),
            {
                "period": "30",
            },
        )
    )

    activity_chart = (
        response.context[
            "activity_chart"
        ]
    )

    assert (
        len(
            activity_chart[
                "labels"
            ]
        )
        == 30
    )

    assert (
        len(
            activity_chart[
                "totals"
            ]
        )
        == 30
    )

    assert (
        len(
            activity_chart[
                "churn"
            ]
        )
        == 30
    )