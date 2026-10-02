from unittest.mock import patch

import pandas as pd
import pytest

from django.core.files.uploadedfile import (
    SimpleUploadedFile,
)

from apps.accounts.models import User
from apps.mlops.models import (
    RetrainingJob,
)
from apps.mlops.tasks import (
    retrain_model_task,
)
from apps.mlops.training import (
    FEATURE_COLUMNS,
    TrainingResult,
    prepare_training_data,
)
from apps.notifications.models import (
    AuditLog,
    Notification,
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture(
    autouse=True
)
def training_settings(
    settings,
    tmp_path,
):
    settings.MEDIA_ROOT = (
        tmp_path
    )

    settings.PREDICTAI_RETRAIN_MIN_ROWS = (
        10
    )


@pytest.fixture
def training_user(
    db,
):
    user = User.objects.create_user(
        email=(
            "training-admin@test.com"
        ),
        password=(
            "StrongPass123!"
        ),
    )

    user.is_staff = True

    user.save(
        update_fields=[
            "is_staff"
        ]
    )

    return user


# ============================================================
# DATASET
# ============================================================


def build_training_dataframe(
    rows=20,
):
    data = []

    for index in range(
        rows
    ):
        churn = (
            "Yes"
            if index % 2
            else "No"
        )

        data.append(
            {
                "gender": (
                    "Female"
                    if index % 2
                    else "Male"
                ),
                "SeniorCitizen": (
                    index % 2
                ),
                "Partner": "Yes",
                "Dependents": "No",
                "tenure": (
                    5 + index
                ),
                "PhoneService": (
                    "Yes"
                ),
                "MultipleLines": (
                    "No"
                ),
                "InternetService": (
                    "DSL"
                ),
                "OnlineSecurity": (
                    "Yes"
                ),
                "OnlineBackup": (
                    "No"
                ),
                "DeviceProtection": (
                    "Yes"
                ),
                "TechSupport": (
                    "No"
                ),
                "StreamingTV": (
                    "Yes"
                ),
                "StreamingMovies": (
                    "No"
                ),
                "Contract": (
                    "Month-to-month"
                ),
                "PaperlessBilling": (
                    "Yes"
                ),
                "PaymentMethod": (
                    "Electronic check"
                ),
                "MonthlyCharges": (
                    60.0
                    + index
                ),
                "TotalCharges": (
                    300.0
                    + (
                        index
                        * 100
                    )
                ),
                "Churn": churn,
            }
        )

    return pd.DataFrame(
        data
    )


# ============================================================
# VALIDATION DATASET
# ============================================================


def test_prepare_training_data(
    tmp_path,
):
    path = (
        tmp_path
        / "training.csv"
    )

    frame = (
        build_training_dataframe()
    )

    frame.to_csv(
        path,
        index=False,
    )

    (
        features,
        target,
    ) = (
        prepare_training_data(
            csv_path=path,
            target_column="Churn",
        )
    )

    assert (
        len(
            features
        )
        == 20
    )

    assert (
        list(
            features.columns
        )
        == FEATURE_COLUMNS
    )

    assert (
        set(
            target.unique()
        )
        == {
            0,
            1,
        }
    )


# ============================================================
# COLONNE MANQUANTE
# ============================================================


def test_training_rejects_missing_feature(
    tmp_path,
):
    path = (
        tmp_path
        / "bad.csv"
    )

    frame = (
        build_training_dataframe()
    )

    frame = frame.drop(
        columns=[
            "Contract"
        ]
    )

    frame.to_csv(
        path,
        index=False,
    )

    with pytest.raises(
        ValueError,
        match=(
            "Colonnes manquantes"
        ),
    ):
        prepare_training_data(
            csv_path=path,
            target_column="Churn",
        )


# ============================================================
# UNE SEULE CLASSE
# ============================================================


def test_training_requires_two_classes(
    tmp_path,
):
    path = (
        tmp_path
        / "single.csv"
    )

    frame = (
        build_training_dataframe()
    )

    frame[
        "Churn"
    ] = "No"

    frame.to_csv(
        path,
        index=False,
    )

    with pytest.raises(
        ValueError,
        match=(
            "deux classes"
        ),
    ):
        prepare_training_data(
            csv_path=path,
            target_column="Churn",
        )


# ============================================================
# JOB HELPER
# ============================================================


def create_job(
    *,
    user,
):
    dataset = (
        SimpleUploadedFile(
            "training.csv",
            b"placeholder",
            content_type=(
                "text/csv"
            ),
        )
    )

    return (
        RetrainingJob.objects
        .create(
            requested_by=user,
            dataset=dataset,
            original_filename=(
                "training.csv"
            ),
            target_column=(
                "Churn"
            ),
            experiment_name=(
                "PredictAI-Churn"
            ),
            registered_model_name=(
                "PredictAI-Churn-Model"
            ),
        )
    )


# ============================================================
# TASK SUCCÈS
# ============================================================


@pytest.mark.django_db
@patch(
    (
        "apps.mlops.tasks."
        "train_and_register_candidate"
    )
)
def test_retraining_task_success(
    mocked_training,
    training_user,
):
    job = create_job(
        user=training_user
    )

    mocked_training.return_value = (
        TrainingResult(
            run_id="run-123",
            model_version="2",
            row_count=100,
            train_rows=80,
            validation_rows=20,
            threshold=0.42,
            metrics={
                "accuracy": 0.85,
                "precision": 0.80,
                "recall": 0.75,
                "f1": 0.77,
                "roc_auc": 0.90,
            },
            parameters={
                "algorithm": (
                    "GradientBoostingClassifier"
                ),
            },
        )
    )

    result = (
        retrain_model_task.run(
            job.pk
        )
    )

    job.refresh_from_db()

    assert (
        result[
            "status"
        ]
        == "succeeded"
    )

    assert (
        job.status
        == RetrainingJob
        .STATUS_SUCCEEDED
    )

    assert (
        job.registered_model_version
        == "2"
    )

    assert (
        job.mlflow_run_id
        == "run-123"
    )

    assert (
        job.threshold
        == pytest.approx(
            0.42
        )
    )

    assert (
        job.metrics[
            "roc_auc"
        ]
        == pytest.approx(
            0.90
        )
    )


# ============================================================
# PAS D'AUTO PROMOTION
# ============================================================


@pytest.mark.django_db
@patch(
    (
        "apps.mlops.tasks."
        "train_and_register_candidate"
    )
)
def test_successful_training_does_not_promote_alias(
    mocked_training,
    training_user,
):
    job = create_job(
        user=training_user
    )

    mocked_training.return_value = (
        TrainingResult(
            run_id="run-no-promote",
            model_version="4",
            row_count=100,
            train_rows=80,
            validation_rows=20,
            threshold=0.40,
            metrics={},
            parameters={},
        )
    )

    with patch(
        (
            "apps.mlops."
            "mlflow_service."
            "promote_model_version"
        )
    ) as mocked_promote:
        retrain_model_task.run(
            job.pk
        )

    mocked_promote.assert_not_called()


# ============================================================
# NOTIFICATION SUCCÈS
# ============================================================


@pytest.mark.django_db
@patch(
    (
        "apps.mlops.tasks."
        "train_and_register_candidate"
    )
)
def test_retraining_success_notifies_admin(
    mocked_training,
    training_user,
):
    job = create_job(
        user=training_user
    )

    mocked_training.return_value = (
        TrainingResult(
            run_id="run-456",
            model_version="3",
            row_count=100,
            train_rows=80,
            validation_rows=20,
            threshold=0.41,
            metrics={},
            parameters={},
        )
    )

    retrain_model_task.run(
        job.pk
    )

    assert (
        Notification.objects.filter(
            user=training_user,
            dedupe_key=(
                "mlops-retraining-success:"
                f"{job.pk}"
            ),
        ).exists()
    )

    assert (
        AuditLog.objects.filter(
            actor=training_user,
            event=(
                "ml.retraining_succeeded"
            ),
            object_id=str(
                job.pk
            ),
        ).exists()
    )


# ============================================================
# TASK ÉCHEC
# ============================================================


@pytest.mark.django_db
@patch(
    (
        "apps.mlops.tasks."
        "train_and_register_candidate"
    )
)
def test_retraining_task_failure(
    mocked_training,
    training_user,
):
    job = create_job(
        user=training_user
    )

    mocked_training.side_effect = (
        RuntimeError(
            "MLflow indisponible"
        )
    )

    result = (
        retrain_model_task.run(
            job.pk
        )
    )

    job.refresh_from_db()

    assert (
        result[
            "status"
        ]
        == "failed"
    )

    assert (
        job.status
        == RetrainingJob
        .STATUS_FAILED
    )

    assert (
        "MLflow indisponible"
        in job.error_message
    )

    assert (
        Notification.objects.filter(
            user=training_user,
            dedupe_key=(
                "mlops-retraining-failed:"
                f"{job.pk}"
            ),
        ).exists()
    )

    assert (
        AuditLog.objects.filter(
            actor=training_user,
            event=(
                "ml.retraining_failed"
            ),
        ).exists()
    )