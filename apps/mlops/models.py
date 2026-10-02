from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.db import models
from django.utils import timezone


# ============================================================
# UPLOAD DATASET
# ============================================================


def retraining_dataset_upload_to(
    instance,
    filename,
):
    """
    Stocke les datasets d'entraînement
    dans un espace séparé des fichiers Batch.
    """

    safe_name = (
        Path(
            filename
        ).name
    )

    unique_name = (
        f"{uuid4().hex}_"
        f"{safe_name}"
    )

    today = (
        timezone.now()
    )

    return (
        "mlops/training/"
        f"{today:%Y/%m}/"
        f"{unique_name}"
    )


# ============================================================
# RETRAINING JOB
# ============================================================


class RetrainingJob(
    models.Model
):
    """
    Représente une demande de réentraînement.

    Important :
    un entraînement terminé ne devient jamais
    automatiquement le modèle @champion.
    """

    STATUS_PENDING = "pending"
    STATUS_RUNNING = "running"
    STATUS_SUCCEEDED = "succeeded"
    STATUS_FAILED = "failed"

    STATUS_CHOICES = [
        (
            STATUS_PENDING,
            "En attente",
        ),
        (
            STATUS_RUNNING,
            "En cours",
        ),
        (
            STATUS_SUCCEEDED,
            "Terminé",
        ),
        (
            STATUS_FAILED,
            "Échec",
        ),
    ]

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name=(
            "ml_retraining_jobs"
        ),
        verbose_name=(
            "Demandé par"
        ),
    )

    dataset = models.FileField(
        upload_to=(
            retraining_dataset_upload_to
        ),
        verbose_name=(
            "Dataset d'entraînement"
        ),
    )

    original_filename = (
        models.CharField(
            max_length=255,
            verbose_name=(
                "Nom du fichier"
            ),
        )
    )

    target_column = (
        models.CharField(
            max_length=100,
            default="Churn",
            verbose_name=(
                "Colonne cible"
            ),
        )
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
        verbose_name="Statut",
    )

    task_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        verbose_name=(
            "ID tâche Celery"
        ),
    )

    row_count = (
        models.PositiveIntegerField(
            default=0,
            verbose_name=(
                "Nombre de lignes"
            ),
        )
    )

    train_rows = (
        models.PositiveIntegerField(
            default=0,
            verbose_name=(
                "Lignes entraînement"
            ),
        )
    )

    validation_rows = (
        models.PositiveIntegerField(
            default=0,
            verbose_name=(
                "Lignes validation"
            ),
        )
    )

    experiment_name = (
        models.CharField(
            max_length=255,
            blank=True,
            default="",
            verbose_name=(
                "Expérience MLflow"
            ),
        )
    )

    registered_model_name = (
        models.CharField(
            max_length=255,
            blank=True,
            default="",
            verbose_name=(
                "Modèle enregistré"
            ),
        )
    )

    mlflow_run_id = (
        models.CharField(
            max_length=255,
            blank=True,
            default="",
            db_index=True,
            verbose_name=(
                "Run MLflow"
            ),
        )
    )

    registered_model_version = (
        models.CharField(
            max_length=50,
            blank=True,
            default="",
            db_index=True,
            verbose_name=(
                "Version MLflow"
            ),
        )
    )

    threshold = models.FloatField(
        null=True,
        blank=True,
        verbose_name=(
            "Seuil recommandé"
        ),
    )

    metrics = models.JSONField(
        default=dict,
        blank=True,
        verbose_name=(
            "Métriques"
        ),
    )

    parameters = models.JSONField(
        default=dict,
        blank=True,
        verbose_name=(
            "Paramètres"
        ),
    )

    error_message = (
        models.TextField(
            blank=True,
            default="",
            verbose_name=(
                "Erreur"
            ),
        )
    )

    created_at = (
        models.DateTimeField(
            auto_now_add=True,
            db_index=True,
            verbose_name=(
                "Créé le"
            ),
        )
    )

    started_at = (
        models.DateTimeField(
            null=True,
            blank=True,
            verbose_name=(
                "Démarré le"
            ),
        )
    )

    completed_at = (
        models.DateTimeField(
            null=True,
            blank=True,
            verbose_name=(
                "Terminé le"
            ),
        )
    )

    class Meta:
        ordering = [
            "-created_at",
            "-id",
        ]

        verbose_name = (
            "Réentraînement ML"
        )

        verbose_name_plural = (
            "Réentraînements ML"
        )

        indexes = [
            models.Index(
                fields=[
                    "status",
                    "-created_at",
                ],
                name=(
                    "mlops_job_status_date_idx"
                ),
            ),
            models.Index(
                fields=[
                    "requested_by",
                    "-created_at",
                ],
                name=(
                    "mlops_job_user_date_idx"
                ),
            ),
        ]

    # ========================================================
    # PROPRIÉTÉS UI
    # ========================================================

    @property
    def status_badge_class(
        self,
    ):
        classes = {
            self.STATUS_PENDING: (
                "text-bg-secondary"
            ),
            self.STATUS_RUNNING: (
                "text-bg-primary"
            ),
            self.STATUS_SUCCEEDED: (
                "text-bg-success"
            ),
            self.STATUS_FAILED: (
                "text-bg-danger"
            ),
        }

        return classes.get(
            self.status,
            "text-bg-secondary",
        )

    @property
    def is_finished(
        self,
    ):
        return (
            self.status
            in {
                self.STATUS_SUCCEEDED,
                self.STATUS_FAILED,
            }
        )

    def __str__(self):
        return (
            f"Retraining #{self.pk} - "
            f"{self.get_status_display()}"
        )