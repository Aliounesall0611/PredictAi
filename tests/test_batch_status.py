import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.batch_services import (
    save_batch_progress,
)
from apps.predictions.models import (
    PredictionBatch,
)


# ============================================================
# UTILISATEURS
# ============================================================


@pytest.fixture
def batch_status_user(db):
    return User.objects.create_user(
        email=(
            "batch-status@test.com"
        ),
        password=(
            "StrongPass123!"
        ),
    )


@pytest.fixture
def other_batch_status_user(db):
    return User.objects.create_user(
        email=(
            "other-batch-status@test.com"
        ),
        password=(
            "StrongPass123!"
        ),
    )


@pytest.fixture
def logged_status_client(
    client,
    batch_status_user,
):
    client.force_login(
        batch_status_user
    )

    return client


# ============================================================
# AUTHENTIFICATION
# ============================================================


@pytest.mark.django_db
def test_batch_status_requires_login(
    client,
    batch_status_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=batch_status_user,
            original_filename=(
                "clients.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PENDING
            ),
            total_rows=10,
        )
    )

    response = client.get(
        reverse(
            "predictions:batch_status",
            kwargs={
                "pk": batch.pk,
            },
        )
    )

    assert (
        response.status_code
        == 302
    )


# ============================================================
# PROPRIÉTAIRE
# ============================================================


@pytest.mark.django_db
def test_batch_status_returns_progress(
    logged_status_client,
    batch_status_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=batch_status_user,
            original_filename=(
                "progress.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PROCESSING
            ),
            total_rows=10,
            successful_rows=4,
            failed_rows=1,
            churn_count=2,
            no_churn_count=2,
            low_risk_count=1,
            medium_risk_count=1,
            high_risk_count=2,
        )
    )

    response = (
        logged_status_client.get(
            reverse(
                "predictions:batch_status",
                kwargs={
                    "pk": batch.pk,
                },
            )
        )
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data[
            "batch_id"
        ]
        == batch.pk
    )

    assert (
        data[
            "status"
        ]
        == "processing"
    )

    assert (
        data[
            "status_label"
        ]
        == "En cours"
    )

    assert (
        data[
            "total_rows"
        ]
        == 10
    )

    assert (
        data[
            "successful_rows"
        ]
        == 4
    )

    assert (
        data[
            "failed_rows"
        ]
        == 1
    )

    assert (
        data[
            "processed_rows"
        ]
        == 5
    )

    assert (
        data[
            "progress_percent"
        ]
        == 50.0
    )

    assert (
        data[
            "is_finished"
        ]
        is False
    )

    assert (
        data[
            "is_completed"
        ]
        is False
    )

    assert (
        data[
            "is_failed"
        ]
        is False
    )


# ============================================================
# BATCH TERMINÉ
# ============================================================


@pytest.mark.django_db
def test_completed_batch_status_is_finished(
    logged_status_client,
    batch_status_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=batch_status_user,
            original_filename=(
                "completed.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_COMPLETED
            ),
            total_rows=5,
            successful_rows=5,
            failed_rows=0,
            churn_count=2,
            no_churn_count=3,
        )
    )

    response = (
        logged_status_client.get(
            reverse(
                "predictions:batch_status",
                kwargs={
                    "pk": batch.pk,
                },
            )
        )
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data[
            "status"
        ]
        == "completed"
    )

    assert (
        data[
            "progress_percent"
        ]
        == 100.0
    )

    assert (
        data[
            "is_finished"
        ]
        is True
    )

    assert (
        data[
            "is_completed"
        ]
        is True
    )

    assert (
        data[
            "is_failed"
        ]
        is False
    )


# ============================================================
# BATCH ÉCHOUÉ
# ============================================================


@pytest.mark.django_db
def test_failed_batch_status_contains_error(
    logged_status_client,
    batch_status_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=batch_status_user,
            original_filename=(
                "failed.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_FAILED
            ),
            total_rows=5,
            successful_rows=1,
            failed_rows=4,
            error_message=(
                "Une erreur de test."
            ),
        )
    )

    response = (
        logged_status_client.get(
            reverse(
                "predictions:batch_status",
                kwargs={
                    "pk": batch.pk,
                },
            )
        )
    )

    assert (
        response.status_code
        == 200
    )

    data = response.json()

    assert (
        data[
            "status"
        ]
        == "failed"
    )

    assert (
        data[
            "is_finished"
        ]
        is True
    )

    assert (
        data[
            "is_failed"
        ]
        is True
    )

    assert (
        data[
            "error_message"
        ]
        == "Une erreur de test."
    )


# ============================================================
# ISOLATION UTILISATEUR
# ============================================================


@pytest.mark.django_db
def test_batch_status_hidden_from_other_user(
    client,
    batch_status_user,
    other_batch_status_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=batch_status_user,
            original_filename=(
                "private.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PROCESSING
            ),
            total_rows=10,
        )
    )

    client.force_login(
        other_batch_status_user
    )

    response = client.get(
        reverse(
            "predictions:batch_status",
            kwargs={
                "pk": batch.pk,
            },
        )
    )

    assert (
        response.status_code
        == 404
    )


# ============================================================
# ENDPOINT GET UNIQUEMENT
# ============================================================


@pytest.mark.django_db
def test_batch_status_rejects_post(
    logged_status_client,
    batch_status_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=batch_status_user,
            original_filename=(
                "clients.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PENDING
            ),
        )
    )

    response = (
        logged_status_client.post(
            reverse(
                "predictions:batch_status",
                kwargs={
                    "pk": batch.pk,
                },
            )
        )
    )

    assert (
        response.status_code
        == 405
    )


# ============================================================
# SAUVEGARDE DE PROGRESSION
# ============================================================


@pytest.mark.django_db
def test_save_batch_progress_persists_values(
    batch_status_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=batch_status_user,
            original_filename=(
                "live.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PROCESSING
            ),
            total_rows=5,
        )
    )

    save_batch_progress(
        batch,
        successful_rows=2,
        failed_rows=1,
        churn_count=1,
        no_churn_count=1,
        low_risk_count=1,
        medium_risk_count=0,
        high_risk_count=1,
        error_messages=[
            (
                "Ligne 4: "
                "donnée invalide"
            ),
        ],
    )

    batch.refresh_from_db()

    assert (
        batch.successful_rows
        == 2
    )

    assert (
        batch.failed_rows
        == 1
    )

    assert (
        batch.processed_rows
        == 3
    )

    assert (
        batch.progress_percent
        == 60.0
    )

    assert (
        batch.churn_count
        == 1
    )

    assert (
        batch.no_churn_count
        == 1
    )

    assert (
        "Ligne 4"
        in batch.error_message
    )


# ============================================================
# MONITEUR HTML
# ============================================================


@pytest.mark.django_db
def test_pending_batch_detail_contains_live_monitor(
    logged_status_client,
    batch_status_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=batch_status_user,
            original_filename=(
                "pending.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PENDING
            ),
            total_rows=50,
        )
    )

    response = (
        logged_status_client.get(
            reverse(
                "predictions:batch_detail",
                kwargs={
                    "pk": batch.pk,
                },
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
        "batch-status-monitor"
        in content
    )

    assert (
        "batch-progress-bar"
        in content
    )

    assert (
        reverse(
            "predictions:batch_status",
            kwargs={
                "pk": batch.pk,
            },
        )
        in content
    )