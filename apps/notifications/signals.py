from __future__ import annotations

from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
)
from django.db.models.signals import (
    post_save,
    pre_save,
)
from django.dispatch import receiver

from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)

from .models import AuditLog
from .services import (
    create_audit_log,
    notify_batch_status,
    notify_high_risk_prediction,
)


# ============================================================
# AUTHENTIFICATION
# ============================================================


@receiver(
    user_logged_in
)
def audit_user_login(
    sender,
    request,
    user,
    **kwargs,
):
    create_audit_log(
        actor=user,
        request=request,
        event="auth.login",
        category=(
            AuditLog
            .CATEGORY_AUTH
        ),
        description=(
            "Connexion au compte PredictAI."
        ),
        object_type="User",
        object_id=user.pk,
    )


@receiver(
    user_logged_out
)
def audit_user_logout(
    sender,
    request,
    user,
    **kwargs,
):
    if user is None:
        return

    create_audit_log(
        actor=user,
        request=request,
        event="auth.logout",
        category=(
            AuditLog
            .CATEGORY_AUTH
        ),
        description=(
            "Déconnexion du compte PredictAI."
        ),
        object_type="User",
        object_id=user.pk,
    )


# ============================================================
# PRÉDICTIONS INDIVIDUELLES
# ============================================================


@receiver(
    post_save,
    sender=Prediction,
)
def audit_prediction_created(
    sender,
    instance,
    created,
    **kwargs,
):
    """
    Le Batch possède son propre journal.

    On ne crée donc ici un événement que
    pour les prédictions individuelles.
    """

    if not created:
        return

    if instance.batch_id is not None:
        return

    create_audit_log(
        actor=instance.user,
        event=(
            "prediction.created"
        ),
        category=(
            AuditLog
            .CATEGORY_PREDICTION
        ),
        description=(
            "Une prédiction individuelle "
            "de churn a été créée."
        ),
        object_type="Prediction",
        object_id=instance.pk,
        metadata={
            "prediction": (
                instance.prediction
            ),
            "prediction_label": (
                instance
                .prediction_label
            ),
            "risk_level": (
                instance.risk_level
            ),
            "churn_probability": (
                instance
                .churn_probability
            ),
            "model_name": (
                instance.model_name
            ),
            "model_version": (
                instance.model_version
            ),
        },
    )

    if (
        instance.risk_level
        == Prediction.RISK_HIGH
    ):
        notify_high_risk_prediction(
            prediction=instance
        )

        create_audit_log(
            actor=instance.user,
            event=(
                "prediction.high_risk"
            ),
            category=(
                AuditLog
                .CATEGORY_PREDICTION
            ),
            description=(
                "Une prédiction individuelle "
                "a atteint le niveau de "
                "risque élevé."
            ),
            object_type=(
                "Prediction"
            ),
            object_id=instance.pk,
            metadata={
                "churn_probability": (
                    instance
                    .churn_probability
                ),
            },
        )


# ============================================================
# MÉMORISATION DU STATUT BATCH
# ============================================================


@receiver(
    pre_save,
    sender=PredictionBatch,
)
def remember_previous_batch_status(
    sender,
    instance,
    **kwargs,
):
    """
    Permet au post_save de détecter un véritable
    changement d'état.

    On évite la requête supplémentaire lorsque
    status n'est pas présent dans update_fields.
    """

    instance._previous_status = None

    if not instance.pk:
        return

    update_fields = (
        kwargs.get(
            "update_fields"
        )
    )

    if (
        update_fields is not None
        and "status"
        not in update_fields
    ):
        return

    previous_status = (
        sender.objects
        .filter(
            pk=instance.pk
        )
        .values_list(
            "status",
            flat=True,
        )
        .first()
    )

    instance._previous_status = (
        previous_status
    )


# ============================================================
# CYCLE DE VIE BATCH
# ============================================================


@receiver(
    post_save,
    sender=PredictionBatch,
)
def audit_batch_status(
    sender,
    instance,
    created,
    **kwargs,
):
    if created:
        create_audit_log(
            actor=instance.user,
            event="batch.created",
            category=(
                AuditLog
                .CATEGORY_BATCH
            ),
            description=(
                "Un nouvel import CSV "
                "a été créé."
            ),
            object_type=(
                "PredictionBatch"
            ),
            object_id=instance.pk,
            metadata={
                "filename": (
                    instance
                    .original_filename
                ),
                "total_rows": (
                    instance.total_rows
                ),
                "status": (
                    instance.status
                ),
            },
        )

        return

    previous_status = getattr(
        instance,
        "_previous_status",
        None,
    )

    if (
        previous_status is None
        or previous_status
        == instance.status
    ):
        return

    events = {
        (
            PredictionBatch
            .STATUS_PROCESSING
        ): (
            "batch.processing",
            (
                "Le traitement de l'import "
                "CSV a démarré."
            ),
        ),
        (
            PredictionBatch
            .STATUS_COMPLETED
        ): (
            "batch.completed",
            (
                "Le traitement de l'import "
                "CSV est terminé."
            ),
        ),
        (
            PredictionBatch
            .STATUS_FAILED
        ): (
            "batch.failed",
            (
                "Le traitement de l'import "
                "CSV a échoué."
            ),
        ),
        (
            PredictionBatch
            .STATUS_PENDING
        ): (
            "batch.pending",
            (
                "L'import CSV est revenu "
                "en attente."
            ),
        ),
    }

    event_data = (
        events.get(
            instance.status
        )
    )

    if event_data is None:
        return

    (
        event_name,
        description,
    ) = event_data

    create_audit_log(
        actor=instance.user,
        event=event_name,
        category=(
            AuditLog
            .CATEGORY_BATCH
        ),
        description=description,
        object_type=(
            "PredictionBatch"
        ),
        object_id=instance.pk,
        metadata={
            "filename": (
                instance
                .original_filename
            ),
            "previous_status": (
                previous_status
            ),
            "status": (
                instance.status
            ),
            "total_rows": (
                instance.total_rows
            ),
            "successful_rows": (
                instance
                .successful_rows
            ),
            "failed_rows": (
                instance.failed_rows
            ),
            "churn_count": (
                instance.churn_count
            ),
        },
    )

    if (
        instance.status
        in {
            (
                PredictionBatch
                .STATUS_COMPLETED
            ),
            (
                PredictionBatch
                .STATUS_FAILED
            ),
        }
    ):
        notify_batch_status(
            batch=instance
        )