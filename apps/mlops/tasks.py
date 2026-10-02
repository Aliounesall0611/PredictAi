from __future__ import annotations

import logging

from celery import shared_task
from django.urls import reverse
from django.utils import timezone

from apps.notifications.models import (
    AuditLog,
    Notification,
)
from apps.notifications.services import (
    create_audit_log,
    create_notification,
)

from .models import (
    RetrainingJob,
)
from .training import (
    train_and_register_candidate,
)


logger = logging.getLogger(
    __name__
)


# ============================================================
# RETRAINING
# ============================================================


@shared_task(
    bind=True,
    name=(
        "mlops."
        "retrain_model"
    ),
)
def retrain_model_task(
    self,
    job_id,
):
    """
    Réentraînement asynchrone.

    Le candidat est enregistré dans MLflow
    mais n'est jamais promu automatiquement.
    """

    try:
        job = (
            RetrainingJob.objects
            .select_related(
                "requested_by"
            )
            .get(
                pk=job_id
            )
        )

    except (
        RetrainingJob
        .DoesNotExist
    ):
        logger.warning(
            (
                "RetrainingJob %s "
                "introuvable."
            ),
            job_id,
        )

        return {
            "status": (
                "missing"
            ),
        }

    if (
        job.status
        != RetrainingJob
        .STATUS_PENDING
    ):
        return {
            "status": (
                job.status
            ),
            "job_id": (
                job.pk
            ),
        }

    # --------------------------------------------------------
    # DÉMARRAGE
    # --------------------------------------------------------

    job.status = (
        RetrainingJob
        .STATUS_RUNNING
    )

    job.started_at = (
        timezone.now()
    )

    current_task_id = str(
        getattr(
            self.request,
            "id",
            "",
        )
        or ""
    )

    if current_task_id:
        job.task_id = (
            current_task_id
        )

    job.error_message = ""

    job.save(
        update_fields=[
            "status",
            "started_at",
            "task_id",
            "error_message",
        ]
    )

    try:
        if not job.dataset:
            raise ValueError(
                (
                    "Dataset "
                    "d'entraînement absent."
                )
            )

        result = (
            train_and_register_candidate(
                csv_path=(
                    job.dataset.path
                ),
                target_column=(
                    job.target_column
                ),
                experiment_name=(
                    job.experiment_name
                ),
                registered_model_name=(
                    job.registered_model_name
                ),
                job_id=job.pk,
            )
        )

    except Exception as exc:
        logger.exception(
            (
                "Échec du "
                "réentraînement #%s."
            ),
            job.pk,
        )

        job.status = (
            RetrainingJob
            .STATUS_FAILED
        )

        job.error_message = str(
            exc
        )[:5000]

        job.completed_at = (
            timezone.now()
        )

        job.save(
            update_fields=[
                "status",
                "error_message",
                "completed_at",
            ]
        )

        if (
            job.requested_by
            is not None
        ):
            create_notification(
                user=(
                    job.requested_by
                ),
                kind=(
                    Notification
                    .KIND_ERROR
                ),
                title=(
                    "Échec du réentraînement ML"
                ),
                message=(
                    f"Le réentraînement "
                    f"#{job.pk} a échoué."
                ),
                url=reverse(
                    "mlops:job_detail",
                    kwargs={
                        "pk": (
                            job.pk
                        ),
                    },
                ),
                dedupe_key=(
                    "mlops-retraining-failed:"
                    f"{job.pk}"
                ),
            )

        create_audit_log(
            actor=(
                job.requested_by
            ),
            event=(
                "ml.retraining_failed"
            ),
            category=(
                AuditLog
                .CATEGORY_SYSTEM
            ),
            description=(
                (
                    "Un réentraînement ML "
                    "a échoué."
                )
            ),
            object_type=(
                "RetrainingJob"
            ),
            object_id=(
                job.pk
            ),
            metadata={
                "error": (
                    job.error_message
                ),
            },
        )

        return {
            "status": "failed",
            "job_id": job.pk,
            "error": (
                job.error_message
            ),
        }

    # --------------------------------------------------------
    # SUCCÈS
    # --------------------------------------------------------

    job.status = (
        RetrainingJob
        .STATUS_SUCCEEDED
    )

    job.row_count = (
        result.row_count
    )

    job.train_rows = (
        result.train_rows
    )

    job.validation_rows = (
        result.validation_rows
    )

    job.threshold = (
        result.threshold
    )

    job.metrics = (
        result.metrics
    )

    job.parameters = (
        result.parameters
    )

    job.mlflow_run_id = (
        result.run_id
    )

    job.registered_model_version = (
        result.model_version
    )

    job.completed_at = (
        timezone.now()
    )

    job.error_message = ""

    job.save(
        update_fields=[
            "status",
            "row_count",
            "train_rows",
            "validation_rows",
            "threshold",
            "metrics",
            "parameters",
            "mlflow_run_id",
            "registered_model_version",
            "completed_at",
            "error_message",
        ]
    )

    if (
        job.requested_by
        is not None
    ):
        create_notification(
            user=(
                job.requested_by
            ),
            kind=(
                Notification
                .KIND_SUCCESS
            ),
            title=(
                "Candidat ML entraîné"
            ),
            message=(
                (
                    f"Le réentraînement "
                    f"#{job.pk} est terminé. "
                    f"MLflow version "
                    f"{result.model_version}. "
                    "Le modèle n'a pas été "
                    "promu automatiquement."
                )
            ),
            url=reverse(
                "mlops:job_detail",
                kwargs={
                    "pk": (
                        job.pk
                    ),
                },
            ),
            dedupe_key=(
                "mlops-retraining-success:"
                f"{job.pk}"
            ),
        )

    create_audit_log(
        actor=(
            job.requested_by
        ),
        event=(
            "ml.retraining_succeeded"
        ),
        category=(
            AuditLog
            .CATEGORY_SYSTEM
        ),
        description=(
            (
                "Un candidat ML "
                "a été entraîné et "
                "enregistré dans MLflow."
            )
        ),
        object_type=(
            "RetrainingJob"
        ),
        object_id=(
            job.pk
        ),
        metadata={
            "run_id": (
                result.run_id
            ),
            "model_version": (
                result.model_version
            ),
            "threshold": (
                result.threshold
            ),
            "metrics": (
                result.metrics
            ),
            "auto_promoted": False,
        },
    )

    return {
        "status": (
            "succeeded"
        ),
        "job_id": (
            job.pk
        ),
        "run_id": (
            result.run_id
        ),
        "model_version": (
            result.model_version
        ),
    }