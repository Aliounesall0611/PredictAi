from types import SimpleNamespace
from unittest.mock import patch

import pytest

from django.core.files.uploadedfile import (
    SimpleUploadedFile,
)
from django.urls import reverse

from apps.accounts.models import User
from apps.mlops.models import (
    RetrainingJob,
)
from apps.notifications.models import (
    AuditLog,
    Notification,
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def staff_user(
    db,
):
    user = User.objects.create_user(
        email="mlops-admin@test.com",
        password="StrongPass123!",
    )

    user.is_staff = True

    user.save(
        update_fields=[
            "is_staff"
        ]
    )

    return user


@pytest.fixture
def normal_user(
    db,
):
    return User.objects.create_user(
        email="mlops-user@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def staff_client(
    client,
    staff_user,
):
    client.force_login(
        staff_user
    )

    return client


@pytest.fixture
def normal_client(
    client,
    normal_user,
):
    client.force_login(
        normal_user
    )

    return client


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


def make_csv(
    filename="training.csv",
):
    content = (
        "gender,SeniorCitizen,Partner,Dependents,"
        "tenure,PhoneService,MultipleLines,"
        "InternetService,OnlineSecurity,"
        "OnlineBackup,DeviceProtection,"
        "TechSupport,StreamingTV,"
        "StreamingMovies,Contract,"
        "PaperlessBilling,PaymentMethod,"
        "MonthlyCharges,TotalCharges,Churn\n"
        "Female,0,Yes,No,12,Yes,No,DSL,"
        "Yes,No,Yes,No,Yes,No,"
        "Month-to-month,Yes,Electronic check,"
        "70.50,846.00,Yes\n"
    )

    return SimpleUploadedFile(
        filename,
        content.encode(
            "utf-8"
        ),
        content_type="text/csv",
    )


# ============================================================
# ACCÈS
# ============================================================


@pytest.mark.django_db
def test_mlops_requires_login(
    client,
):
    response = client.get(
        reverse(
            "mlops:dashboard"
        )
    )

    assert (
        response.status_code
        == 302
    )


@pytest.mark.django_db
def test_mlops_rejects_non_staff(
    normal_client,
):
    response = (
        normal_client.get(
            reverse(
                "mlops:dashboard"
            )
        )
    )

    assert (
        response.status_code
        == 403
    )


# ============================================================
# DASHBOARD
# ============================================================


@pytest.mark.django_db
@patch(
    (
        "apps.mlops.views."
        "get_registry_snapshot"
    )
)
def test_mlops_dashboard_loads(
    mocked_registry,
    staff_client,
):
    mocked_registry.return_value = {
        "available": True,
        "error": "",
        "tracking_uri": (
            "http://localhost:5050"
        ),
        "model_name": "Test Model",
        "alias": "champion",
        "active_version": "1",
        "versions": [],
    }

    response = staff_client.get(
        reverse(
            "mlops:dashboard"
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
        "Administration Machine Learning"
        in content
    )

    assert (
        "Nouveau réentraînement"
        in content
    )


# ============================================================
# CRÉATION JOB
# ============================================================


@pytest.mark.django_db
@patch(
    (
        "apps.mlops.views."
        "retrain_model_task.delay"
    )
)
def test_staff_can_create_retraining_job(
    mocked_delay,
    staff_client,
    staff_user,
):
    mocked_delay.return_value = (
        SimpleNamespace(
            id="task-test-123"
        )
    )

    response = staff_client.post(
        reverse(
            "mlops:retrain"
        ),
        {
            "dataset": (
                make_csv()
            ),
            "target_column": (
                "Churn"
            ),
        },
    )

    assert (
        response.status_code
        == 302
    )

    job = (
        RetrainingJob.objects
        .get()
    )

    assert (
        job.requested_by
        == staff_user
    )

    assert (
        job.status
        == RetrainingJob
        .STATUS_PENDING
    )

    assert (
        job.task_id
        == "task-test-123"
    )

    assert (
        job.original_filename
        == "training.csv"
    )

    mocked_delay.assert_called_once_with(
        job.pk
    )


# ============================================================
# CSV INVALIDE
# ============================================================


@pytest.mark.django_db
def test_retraining_rejects_non_csv(
    staff_client,
):
    bad_file = (
        SimpleUploadedFile(
            "training.txt",
            b"not csv",
            content_type=(
                "text/plain"
            ),
        )
    )

    response = staff_client.post(
        reverse(
            "mlops:retrain"
        ),
        {
            "dataset": bad_file,
            "target_column": (
                "Churn"
            ),
        },
    )

    assert (
        response.status_code
        == 400
    )

    assert (
        RetrainingJob.objects
        .count()
        == 0
    )


# ============================================================
# GET INTERDIT AU RETRAINING
# ============================================================


@pytest.mark.django_db
def test_retraining_requires_post(
    staff_client,
):
    response = staff_client.get(
        reverse(
            "mlops:retrain"
        )
    )

    assert (
        response.status_code
        == 405
    )


# ============================================================
# DETAIL JOB
# ============================================================


@pytest.mark.django_db
def test_staff_can_open_job_detail(
    staff_client,
    staff_user,
):
    job = (
        RetrainingJob.objects.create(
            requested_by=staff_user,
            dataset=make_csv(),
            original_filename=(
                "training.csv"
            ),
            target_column="Churn",
        )
    )

    response = staff_client.get(
        reverse(
            "mlops:job_detail",
            kwargs={
                "pk": job.pk,
            },
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        f"Job #{job.pk}"
        in response.content.decode(
            "utf-8"
        )
    )


# ============================================================
# PROMOTION
# ============================================================


@pytest.mark.django_db
@patch(
    (
        "apps.mlops.views."
        "promote_model_version"
    )
)
def test_staff_can_promote_model(
    mocked_promote,
    staff_client,
    staff_user,
):
    mocked_promote.return_value = {
        "model_name": (
            "PredictAI-Churn-Model"
        ),
        "alias": "champion",
        "previous_version": "1",
        "version": "2",
    }

    response = staff_client.post(
        reverse(
            "mlops:promote"
        ),
        {
            "version": "2",
        },
    )

    assert (
        response.status_code
        == 302
    )

    mocked_promote.assert_called_once_with(
        version="2"
    )

    assert (
        AuditLog.objects.filter(
            actor=staff_user,
            event=(
                "ml.model_promoted"
            ),
        ).exists()
    )

    assert (
        Notification.objects.filter(
            user=staff_user,
            title=(
                "Version MLflow promue"
            ),
        ).exists()
    )


# ============================================================
# PROMOTION NON STAFF
# ============================================================


@pytest.mark.django_db
def test_non_staff_cannot_promote_model(
    normal_client,
):
    response = (
        normal_client.post(
            reverse(
                "mlops:promote"
            ),
            {
                "version": "2",
            },
        )
    )

    assert (
        response.status_code
        == 403
    )


# ============================================================
# PROMOTION GET INTERDITE
# ============================================================


@pytest.mark.django_db
def test_promotion_requires_post(
    staff_client,
):
    response = staff_client.get(
        reverse(
            "mlops:promote"
        )
    )

    assert (
        response.status_code
        == 405
    )