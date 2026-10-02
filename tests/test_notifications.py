from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications.models import (
    AuditLog,
    Notification,
)
from apps.notifications.services import (
    create_notification,
)
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def notification_user(
    db,
):
    return User.objects.create_user(
        email=(
            "notification@test.com"
        ),
        password=(
            "StrongPass123!"
        ),
    )


@pytest.fixture
def other_notification_user(
    db,
):
    return User.objects.create_user(
        email=(
            "notification-other@test.com"
        ),
        password=(
            "StrongPass123!"
        ),
    )


@pytest.fixture
def notification_client(
    client,
    notification_user,
):
    client.force_login(
        notification_user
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
):
    return (
        Prediction.objects.create(
            user=user,
            batch=batch,
            input_data={
                "gender": "Female",
                "tenure": 12,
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
            risk_level=risk_level,
            threshold=0.30,
            model_name=(
                "PredictAI Test"
            ),
            model_version=(
                "1.0.0"
            ),
        )
    )


# ============================================================
# AUTHENTIFICATION
# ============================================================


@pytest.mark.django_db
def test_notifications_require_login(
    client,
):
    response = client.get(
        reverse(
            "notifications:list"
        )
    )

    assert (
        response.status_code
        == 302
    )


# ============================================================
# PAGE
# ============================================================


@pytest.mark.django_db
def test_notifications_page_loads(
    notification_client,
):
    response = (
        notification_client.get(
            reverse(
                "notifications:list"
            )
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        "Notifications"
        in response.content.decode(
            "utf-8"
        )
    )


# ============================================================
# RISQUE ÉLEVÉ
# ============================================================


@pytest.mark.django_db
def test_high_risk_manual_prediction_creates_notification(
    notification_user,
):
    prediction = (
        create_prediction(
            user=notification_user,
            probability=0.90,
            prediction=1,
            risk_level="high",
        )
    )

    notification = (
        Notification.objects.get(
            user=notification_user,
            dedupe_key=(
                "prediction-high-risk:"
                f"{prediction.pk}"
            ),
        )
    )

    assert (
        notification.kind
        == Notification.KIND_WARNING
    )

    assert (
        notification.is_read
        is False
    )

    assert (
        str(
            prediction.pk
        )
        in notification.url
    )


# ============================================================
# RISQUE FAIBLE
# ============================================================


@pytest.mark.django_db
def test_low_risk_prediction_does_not_create_notification(
    notification_user,
):
    create_prediction(
        user=notification_user,
        probability=0.20,
        prediction=0,
        risk_level="low",
    )

    assert (
        Notification.objects.filter(
            user=notification_user
        ).count()
        == 0
    )


# ============================================================
# BATCH : PAS DE SPAM CLIENT PAR CLIENT
# ============================================================


@pytest.mark.django_db
def test_batch_prediction_does_not_create_individual_notification(
    notification_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=notification_user,
            original_filename=(
                "clients.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PENDING
            ),
        )
    )

    create_prediction(
        user=notification_user,
        batch=batch,
        probability=0.90,
        prediction=1,
        risk_level="high",
    )

    assert not (
        Notification.objects.filter(
            user=notification_user,
            dedupe_key__startswith=(
                "prediction-high-risk:"
            ),
        ).exists()
    )


# ============================================================
# FIN BATCH
# ============================================================


@pytest.mark.django_db
def test_completed_batch_creates_notification(
    notification_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=notification_user,
            original_filename=(
                "completed.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PENDING
            ),
            total_rows=10,
        )
    )

    batch.status = (
        PredictionBatch
        .STATUS_COMPLETED
    )

    batch.successful_rows = 9
    batch.failed_rows = 1
    batch.churn_count = 4

    batch.completed_at = (
        timezone.now()
    )

    batch.save(
        update_fields=[
            "status",
            "successful_rows",
            "failed_rows",
            "churn_count",
            "completed_at",
        ]
    )

    notification = (
        Notification.objects.get(
            user=notification_user,
            dedupe_key=(
                "batch-completed:"
                f"{batch.pk}"
            ),
        )
    )

    assert (
        notification.kind
        == Notification.KIND_SUCCESS
    )

    assert (
        "completed.csv"
        in notification.message
    )


# ============================================================
# BATCH ÉCHEC
# ============================================================


@pytest.mark.django_db
def test_failed_batch_creates_notification(
    notification_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=notification_user,
            original_filename=(
                "failed.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PENDING
            ),
        )
    )

    batch.status = (
        PredictionBatch
        .STATUS_FAILED
    )

    batch.save(
        update_fields=[
            "status",
        ]
    )

    assert (
        Notification.objects.filter(
            user=notification_user,
            dedupe_key=(
                "batch-failed:"
                f"{batch.pk}"
            ),
        ).exists()
    )


# ============================================================
# DÉDUPLICATION BATCH
# ============================================================


@pytest.mark.django_db
def test_batch_final_notification_is_not_duplicated(
    notification_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=notification_user,
            original_filename=(
                "dedupe.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PENDING
            ),
        )
    )

    batch.status = (
        PredictionBatch
        .STATUS_COMPLETED
    )

    batch.save(
        update_fields=[
            "status",
        ]
    )

    batch.save(
        update_fields=[
            "status",
        ]
    )

    assert (
        Notification.objects.filter(
            user=notification_user,
            dedupe_key=(
                "batch-completed:"
                f"{batch.pk}"
            ),
        ).count()
        == 1
    )


# ============================================================
# ISOLATION
# ============================================================


@pytest.mark.django_db
def test_notification_list_is_user_isolated(
    notification_client,
    notification_user,
    other_notification_user,
):
    create_notification(
        user=notification_user,
        kind=(
            Notification
            .KIND_INFO
        ),
        title="Ma notification",
        message="Visible.",
    )

    create_notification(
        user=other_notification_user,
        kind=(
            Notification
            .KIND_INFO
        ),
        title=(
            "Notification privée"
        ),
        message="Invisible.",
    )

    response = (
        notification_client.get(
            reverse(
                "notifications:list"
            )
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Ma notification"
        in content
    )

    assert (
        "Notification privée"
        not in content
    )


# ============================================================
# MARQUER COMME LUE
# ============================================================


@pytest.mark.django_db
def test_user_can_mark_notification_as_read(
    notification_client,
    notification_user,
):
    (
        notification,
        _,
    ) = create_notification(
        user=notification_user,
        kind=(
            Notification
            .KIND_INFO
        ),
        title="Test",
        message="Test lecture",
    )

    response = (
        notification_client.post(
            reverse(
                (
                    "notifications:"
                    "mark_read"
                ),
                kwargs={
                    "pk": (
                        notification.pk
                    ),
                },
            ),
            {
                "next": (
                    reverse(
                        "notifications:list"
                    )
                ),
            },
        )
    )

    assert (
        response.status_code
        == 302
    )

    notification.refresh_from_db()

    assert (
        notification.is_read
        is True
    )

    assert (
        notification.read_at
        is not None
    )


# ============================================================
# GET NE MODIFIE PAS
# ============================================================


@pytest.mark.django_db
def test_mark_read_rejects_get(
    notification_client,
    notification_user,
):
    (
        notification,
        _,
    ) = create_notification(
        user=notification_user,
        kind=(
            Notification
            .KIND_INFO
        ),
        title="Test",
        message="Test",
    )

    response = (
        notification_client.get(
            reverse(
                (
                    "notifications:"
                    "mark_read"
                ),
                kwargs={
                    "pk": (
                        notification.pk
                    ),
                },
            )
        )
    )

    assert (
        response.status_code
        == 405
    )

    notification.refresh_from_db()

    assert (
        notification.is_read
        is False
    )


# ============================================================
# NOTIFICATION D'UN AUTRE UTILISATEUR
# ============================================================


@pytest.mark.django_db
def test_other_user_notification_cannot_be_marked_as_read(
    notification_client,
    other_notification_user,
):
    (
        notification,
        _,
    ) = create_notification(
        user=other_notification_user,
        kind=(
            Notification
            .KIND_INFO
        ),
        title="Privée",
        message="Privée",
    )

    response = (
        notification_client.post(
            reverse(
                (
                    "notifications:"
                    "mark_read"
                ),
                kwargs={
                    "pk": (
                        notification.pk
                    ),
                },
            )
        )
    )

    assert (
        response.status_code
        == 404
    )

    notification.refresh_from_db()

    assert (
        notification.is_read
        is False
    )


# ============================================================
# TOUT MARQUER COMME LU
# ============================================================


@pytest.mark.django_db
def test_mark_all_notifications_read(
    notification_client,
    notification_user,
):
    for index in range(
        3
    ):
        create_notification(
            user=notification_user,
            kind=(
                Notification
                .KIND_INFO
            ),
            title=(
                f"Notification {index}"
            ),
            message="Test",
        )

    response = (
        notification_client.post(
            reverse(
                (
                    "notifications:"
                    "mark_all_read"
                )
            )
        )
    )

    assert (
        response.status_code
        == 302
    )

    assert not (
        Notification.objects.filter(
            user=notification_user,
            is_read=False,
        ).exists()
    )


# ============================================================
# FILTRE NON LU
# ============================================================


@pytest.mark.django_db
def test_notification_unread_filter(
    notification_client,
    notification_user,
):
    (
        read_notification,
        _,
    ) = create_notification(
        user=notification_user,
        kind=(
            Notification
            .KIND_INFO
        ),
        title="Déjà lue",
        message="Test",
    )

    read_notification.is_read = True
    read_notification.read_at = (
        timezone.now()
    )

    read_notification.save(
        update_fields=[
            "is_read",
            "read_at",
        ]
    )

    create_notification(
        user=notification_user,
        kind=(
            Notification
            .KIND_WARNING
        ),
        title="Encore non lue",
        message="Test",
    )

    response = (
        notification_client.get(
            reverse(
                "notifications:list"
            ),
            {
                "status": "unread",
            },
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Encore non lue"
        in content
    )

    assert (
        "Déjà lue"
        not in content
    )