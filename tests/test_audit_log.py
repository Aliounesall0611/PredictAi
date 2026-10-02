import pytest
from django.urls import reverse
from django.contrib.auth.signals import (
    user_logged_in,
)
from django.test import RequestFactory

from apps.accounts.models import User
from apps.notifications.models import (
    AuditLog,
)
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def audit_user(
    db,
):
    return User.objects.create_user(
        email="audit@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def other_audit_user(
    db,
):
    return User.objects.create_user(
        email=(
            "audit-other@test.com"
        ),
        password=(
            "StrongPass123!"
        ),
    )


@pytest.fixture
def audit_client(
    client,
    audit_user,
):
    client.force_login(
        audit_user
    )

    return client


# ============================================================
# LOGIN
# ============================================================


@pytest.mark.django_db
def test_login_is_audited(
    client,
    audit_user,
):
    client.force_login(
        audit_user
    )

    assert (
        AuditLog.objects.filter(
            actor=audit_user,
            event="auth.login",
        ).exists()
    )


# ============================================================
# LOGOUT
# ============================================================


@pytest.mark.django_db
def test_logout_is_audited(
    client,
    audit_user,
):
    client.force_login(
        audit_user
    )

    client.logout()

    assert (
        AuditLog.objects.filter(
            actor=audit_user,
            event="auth.logout",
        ).exists()
    )


# ============================================================
# PRÉDICTION
# ============================================================


@pytest.mark.django_db
def test_manual_prediction_is_audited(
    audit_user,
):
    prediction = (
        Prediction.objects.create(
            user=audit_user,
            input_data={
                "gender": "Female",
                "tenure": 12,
            },
            prediction=1,
            prediction_label=(
                "Churn"
            ),
            churn_probability=0.80,
            risk_level="high",
            threshold=0.30,
            model_name=(
                "PredictAI Test"
            ),
            model_version=(
                "1.0.0"
            ),
        )
    )

    log = (
        AuditLog.objects.get(
            actor=audit_user,
            event=(
                "prediction.created"
            ),
            object_id=str(
                prediction.pk
            ),
        )
    )

    assert (
        log.category
        == AuditLog
        .CATEGORY_PREDICTION
    )

    assert (
        log.metadata[
            "risk_level"
        ]
        == "high"
    )


# ============================================================
# RISQUE ÉLEVÉ
# ============================================================


@pytest.mark.django_db
def test_high_risk_event_is_audited(
    audit_user,
):
    prediction = (
        Prediction.objects.create(
            user=audit_user,
            input_data={},
            prediction=1,
            prediction_label="Churn",
            churn_probability=0.90,
            risk_level="high",
            threshold=0.30,
            model_name="Test",
            model_version="1.0",
        )
    )

    assert (
        AuditLog.objects.filter(
            actor=audit_user,
            event=(
                "prediction.high_risk"
            ),
            object_id=str(
                prediction.pk
            ),
        ).exists()
    )


# ============================================================
# PRÉDICTION BATCH : PAS D'AUDIT UNITAIRE
# ============================================================


@pytest.mark.django_db
def test_batch_prediction_does_not_create_manual_prediction_audit(
    audit_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=audit_user,
            original_filename=(
                "clients.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PENDING
            ),
        )
    )

    prediction = (
        Prediction.objects.create(
            user=audit_user,
            batch=batch,
            input_data={},
            prediction=1,
            prediction_label="Churn",
            churn_probability=0.90,
            risk_level="high",
            threshold=0.30,
            model_name="Test",
            model_version="1.0",
        )
    )

    assert not (
        AuditLog.objects.filter(
            event=(
                "prediction.created"
            ),
            object_id=str(
                prediction.pk
            ),
        ).exists()
    )


# ============================================================
# BATCH CRÉÉ
# ============================================================


@pytest.mark.django_db
def test_batch_creation_is_audited(
    audit_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=audit_user,
            original_filename=(
                "audit.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PENDING
            ),
        )
    )

    assert (
        AuditLog.objects.filter(
            actor=audit_user,
            event="batch.created",
            object_id=str(
                batch.pk
            ),
        ).exists()
    )


# ============================================================
# CHANGEMENT STATUT BATCH
# ============================================================


@pytest.mark.django_db
def test_batch_completion_is_audited(
    audit_user,
):
    batch = (
        PredictionBatch.objects.create(
            user=audit_user,
            original_filename=(
                "complete.csv"
            ),
            status=(
                PredictionBatch
                .STATUS_PENDING
            ),
        )
    )

    batch.status = (
        PredictionBatch
        .STATUS_PROCESSING
    )

    batch.save(
        update_fields=[
            "status"
        ]
    )

    assert (
        AuditLog.objects.filter(
            actor=audit_user,
            event=(
                "batch.processing"
            ),
            object_id=str(
                batch.pk
            ),
        ).exists()
    )

    batch.status = (
        PredictionBatch
        .STATUS_COMPLETED
    )

    batch.save(
        update_fields=[
            "status"
        ]
    )

    assert (
        AuditLog.objects.filter(
            actor=audit_user,
            event=(
                "batch.completed"
            ),
            object_id=str(
                batch.pk
            ),
        ).exists()
    )


# ============================================================
# PAGE ACTIVITÉ
# ============================================================


@pytest.mark.django_db
def test_activity_page_loads(
    audit_client,
):
    response = (
        audit_client.get(
            reverse(
                "notifications:activity"
            )
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        "Journal d'activité"
        in response.content.decode(
            "utf-8"
        )
    )


# ============================================================
# ISOLATION JOURNAL
# ============================================================


@pytest.mark.django_db
def test_activity_log_is_user_isolated(
    audit_client,
    audit_user,
    other_audit_user,
):
    AuditLog.objects.create(
        actor=audit_user,
        actor_email=(
            audit_user.email
        ),
        event="system.mine",
        category=(
            AuditLog.CATEGORY_SYSTEM
        ),
        description=(
            "Événement personnel visible."
        ),
    )

    AuditLog.objects.create(
        actor=other_audit_user,
        actor_email=(
            other_audit_user.email
        ),
        event="system.private",
        category=(
            AuditLog.CATEGORY_SYSTEM
        ),
        description=(
            "Événement privé invisible."
        ),
    )

    response = (
        audit_client.get(
            reverse(
                "notifications:activity"
            )
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Événement personnel visible."
        in content
    )

    assert (
        "Événement privé invisible."
        not in content
    )


# ============================================================
# FILTRE CATÉGORIE
# ============================================================


@pytest.mark.django_db
def test_activity_category_filter(
    audit_client,
    audit_user,
):
    AuditLog.objects.create(
        actor=audit_user,
        actor_email=(
            audit_user.email
        ),
        event=(
            "prediction.custom"
        ),
        category=(
            AuditLog
            .CATEGORY_PREDICTION
        ),
        description=(
            "Prédiction visible."
        ),
    )

    AuditLog.objects.create(
        actor=audit_user,
        actor_email=(
            audit_user.email
        ),
        event="batch.custom",
        category=(
            AuditLog
            .CATEGORY_BATCH
        ),
        description=(
            "Batch invisible."
        ),
    )

    response = (
        audit_client.get(
            reverse(
                "notifications:activity"
            ),
            {
                "category": (
                    "prediction"
                ),
            },
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "Prédiction visible."
        in content
    )

    assert (
        "Batch invisible."
        not in content
    )


# ============================================================
# RECHERCHE
# ============================================================


@pytest.mark.django_db
def test_activity_search(
    audit_client,
    audit_user,
):
    AuditLog.objects.create(
        actor=audit_user,
        actor_email=(
            audit_user.email
        ),
        event="custom.alpha",
        category=(
            AuditLog.CATEGORY_SYSTEM
        ),
        description=(
            "Événement AlphaUnique."
        ),
    )

    AuditLog.objects.create(
        actor=audit_user,
        actor_email=(
            audit_user.email
        ),
        event="custom.beta",
        category=(
            AuditLog.CATEGORY_SYSTEM
        ),
        description=(
            "Événement BetaUnique."
        ),
    )

    response = (
        audit_client.get(
            reverse(
                "notifications:activity"
            ),
            {
                "q": "AlphaUnique",
            },
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "AlphaUnique"
        in content
    )

    assert (
        "BetaUnique"
        not in content
    )


# ============================================================
# MÉTADONNÉES AUTH
# ============================================================


@pytest.mark.django_db
def test_login_audit_keeps_request_metadata(
    audit_user,
):
    """
    Vérifie que le signal de connexion
    enregistre correctement les métadonnées
    d'une vraie requête HTTP simulée.

    force_login() n'est volontairement pas
    utilisé ici car cette méthode interne
    du client Django ne transporte pas tous
    les headers comme une requête classique.
    """

    request = (
        RequestFactory().get(
            "/login/",
            HTTP_USER_AGENT=(
                "PredictAI-Test-Agent"
            ),
            REMOTE_ADDR=(
                "127.0.0.1"
            ),
        )
    )

    user_logged_in.send(
        sender=User,
        request=request,
        user=audit_user,
    )

    log = (
        AuditLog.objects
        .filter(
            actor=audit_user,
            event="auth.login",
        )
        .latest(
            "created_at"
        )
    )

    assert (
        log.user_agent
        == "PredictAI-Test-Agent"
    )

    assert (
        log.ip_address
        == "127.0.0.1"
    )