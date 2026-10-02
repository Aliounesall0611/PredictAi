from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.files.uploadedfile import (
    SimpleUploadedFile,
)
from django.utils import timezone

from apps.accounts.models import User
from apps.predictions.batch_services import (
    prepare_batch_upload,
)
from apps.predictions.models import (
    PredictionBatch,
)
from apps.predictions.tasks import (
    cleanup_old_batch_files_task,
    recover_stale_batches_task,
)


# ============================================================
# CSV
# ============================================================


CSV_HEADER = (
    "gender,SeniorCitizen,Partner,Dependents,"
    "tenure,PhoneService,MultipleLines,"
    "InternetService,OnlineSecurity,"
    "OnlineBackup,DeviceProtection,"
    "TechSupport,StreamingTV,"
    "StreamingMovies,Contract,"
    "PaperlessBilling,PaymentMethod,"
    "MonthlyCharges,TotalCharges\n"
)


VALID_ROW = (
    "Female,0,Yes,No,"
    "12,Yes,No,"
    "DSL,Yes,No,Yes,"
    "No,Yes,No,"
    "Month-to-month,Yes,"
    "Electronic check,"
    "70.50,846.00\n"
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture(
    autouse=True
)
def temporary_media_root(
    settings,
    tmp_path,
):
    settings.MEDIA_ROOT = (
        tmp_path
    )


@pytest.fixture
def maintenance_user(db):
    return User.objects.create_user(
        email=(
            "maintenance@test.com"
        ),
        password=(
            "StrongPass123!"
        ),
    )


def make_valid_csv():
    return SimpleUploadedFile(
        "maintenance.csv",
        (
            CSV_HEADER
            + VALID_ROW
        ).encode(
            "utf-8"
        ),
        content_type="text/csv",
    )


# ============================================================
# ACTIVITÉ INITIALE
# ============================================================


@pytest.mark.django_db
def test_new_batch_has_last_activity(
    maintenance_user,
):
    before = timezone.now()

    batch = prepare_batch_upload(
        uploaded_file=(
            make_valid_csv()
        ),
        user=maintenance_user,
    )

    assert (
        batch.last_activity_at
        is not None
    )

    assert (
        batch.last_activity_at
        >= before
    )


# ============================================================
# BATCH PROCESSING BLOQUÉ
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.tasks."
    "process_batch_task.delay"
)
def test_stale_processing_batch_is_requeued(
    mocked_delay,
    maintenance_user,
):
    old_activity = (
        timezone.now()
        - timedelta(
            minutes=30
        )
    )

    batch = (
        PredictionBatch.objects.create(
            user=maintenance_user,
            original_filename=(
                "stale.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PROCESSING
            ),
            total_rows=10,
            last_activity_at=(
                old_activity
            ),
        )
    )

    result = (
        recover_stale_batches_task.run(
            stale_minutes=10
        )
    )

    batch.refresh_from_db()

    assert (
        batch.status
        == PredictionBatch
        .STATUS_PENDING
    )

    assert (
        batch.completed_at
        is None
    )

    assert (
        "reprise automatique"
        in batch.error_message.lower()
    )

    mocked_delay.assert_called_once_with(
        batch.pk
    )

    assert (
        result[
            "recovered"
        ]
        == 1
    )


# ============================================================
# BATCH RÉCENT
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.tasks."
    "process_batch_task.delay"
)
def test_recent_processing_batch_is_not_requeued(
    mocked_delay,
    maintenance_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=maintenance_user,
            original_filename=(
                "active.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PROCESSING
            ),
            total_rows=10,
            last_activity_at=(
                timezone.now()
            ),
        )
    )

    result = (
        recover_stale_batches_task.run(
            stale_minutes=10
        )
    )

    batch.refresh_from_db()

    assert (
        batch.status
        == PredictionBatch
        .STATUS_PROCESSING
    )

    mocked_delay.assert_not_called()

    assert (
        result[
            "recovered"
        ]
        == 0
    )


# ============================================================
# BATCH TERMINÉ
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions.tasks."
    "process_batch_task.delay"
)
def test_completed_batch_is_never_requeued(
    mocked_delay,
    maintenance_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=maintenance_user,
            original_filename=(
                "done.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_COMPLETED
            ),
            total_rows=5,
            successful_rows=5,
            last_activity_at=(
                timezone.now()
                - timedelta(
                    hours=5
                )
            ),
            completed_at=(
                timezone.now()
                - timedelta(
                    hours=5
                )
            ),
        )
    )

    recover_stale_batches_task.run(
        stale_minutes=10
    )

    batch.refresh_from_db()

    assert (
        batch.status
        == PredictionBatch
        .STATUS_COMPLETED
    )

    mocked_delay.assert_not_called()


# ============================================================
# NETTOYAGE ANCIEN CSV
# ============================================================


@pytest.mark.django_db
def test_old_completed_batch_file_is_deleted(
    maintenance_user,
):
    batch = prepare_batch_upload(
        uploaded_file=(
            make_valid_csv()
        ),
        user=maintenance_user,
    )

    file_name = (
        batch.source_file.name
    )

    storage = (
        batch.source_file.storage
    )

    assert (
        storage.exists(
            file_name
        )
    )

    batch.status = (
        PredictionBatch
        .STATUS_COMPLETED
    )

    batch.completed_at = (
        timezone.now()
        - timedelta(
            days=30
        )
    )

    batch.save(
        update_fields=[
            "status",
            "completed_at",
        ]
    )

    result = (
        cleanup_old_batch_files_task.run(
            retention_days=7
        )
    )

    batch.refresh_from_db()

    assert (
        batch.source_file.name
        == ""
    )

    assert (
        storage.exists(
            file_name
        )
        is False
    )

    assert (
        result[
            "deleted_files"
        ]
        == 1
    )


# ============================================================
# CSV RÉCENT CONSERVÉ
# ============================================================


@pytest.mark.django_db
def test_recent_completed_batch_file_is_kept(
    maintenance_user,
):
    batch = prepare_batch_upload(
        uploaded_file=(
            make_valid_csv()
        ),
        user=maintenance_user,
    )

    file_name = (
        batch.source_file.name
    )

    storage = (
        batch.source_file.storage
    )

    batch.status = (
        PredictionBatch
        .STATUS_COMPLETED
    )

    batch.completed_at = (
        timezone.now()
    )

    batch.save(
        update_fields=[
            "status",
            "completed_at",
        ]
    )

    result = (
        cleanup_old_batch_files_task.run(
            retention_days=7
        )
    )

    batch.refresh_from_db()

    assert bool(
        batch.source_file
    )

    assert (
        storage.exists(
            file_name
        )
        is True
    )

    assert (
        result[
            "deleted_files"
        ]
        == 0
    )


# ============================================================
# BATCH EN COURS : NE JAMAIS SUPPRIMER
# ============================================================


@pytest.mark.django_db
def test_processing_batch_file_is_never_deleted(
    maintenance_user,
):
    batch = prepare_batch_upload(
        uploaded_file=(
            make_valid_csv()
        ),
        user=maintenance_user,
    )

    file_name = (
        batch.source_file.name
    )

    storage = (
        batch.source_file.storage
    )

    batch.status = (
        PredictionBatch
        .STATUS_PROCESSING
    )

    batch.save(
        update_fields=[
            "status",
        ]
    )

    cleanup_old_batch_files_task.run(
        retention_days=1
    )

    batch.refresh_from_db()

    assert bool(
        batch.source_file
    )

    assert (
        storage.exists(
            file_name
        )
        is True
    )