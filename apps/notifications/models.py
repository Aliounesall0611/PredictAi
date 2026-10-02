from __future__ import annotations

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


# ============================================================
# NOTIFICATION
# ============================================================


class Notification(
    models.Model
):
    """
    Notification interne destinée
    à un utilisateur PredictAI.
    """

    KIND_INFO = "info"
    KIND_SUCCESS = "success"
    KIND_WARNING = "warning"
    KIND_ERROR = "error"

    KIND_CHOICES = [
        (
            KIND_INFO,
            "Information",
        ),
        (
            KIND_SUCCESS,
            "Succès",
        ),
        (
            KIND_WARNING,
            "Attention",
        ),
        (
            KIND_ERROR,
            "Erreur",
        ),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Utilisateur",
    )

    kind = models.CharField(
        max_length=20,
        choices=KIND_CHOICES,
        default=KIND_INFO,
        db_index=True,
        verbose_name="Type",
    )

    title = models.CharField(
        max_length=160,
        verbose_name="Titre",
    )

    message = models.TextField(
        verbose_name="Message",
    )

    url = models.CharField(
        max_length=500,
        blank=True,
        default="",
        verbose_name="Lien",
    )

    dedupe_key = models.CharField(
        max_length=255,
        blank=True,
        default="",
        db_index=True,
        verbose_name=(
            "Clé de déduplication"
        ),
    )

    is_read = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name="Lue",
    )

    read_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Date de lecture",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name="Date de création",
    )

    class Meta:
        ordering = [
            "-created_at",
            "-id",
        ]

        verbose_name = "Notification"

        verbose_name_plural = (
            "Notifications"
        )

        indexes = [
            models.Index(
                fields=[
                    "user",
                    "is_read",
                    "-created_at",
                ],
                name=(
                    "notification_user_read_idx"
                ),
            ),
            models.Index(
                fields=[
                    "user",
                    "-created_at",
                ],
                name=(
                    "notification_user_date_idx"
                ),
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "user",
                    "dedupe_key",
                ],
                condition=~Q(
                    dedupe_key=""
                ),
                name=(
                    "notification_user_dedupe_uniq"
                ),
            ),
        ]

    # ========================================================
    # AFFICHAGE
    # ========================================================

    @property
    def icon_class(self):
        classes = {
            self.KIND_INFO: (
                "bi-info-circle-fill"
            ),
            self.KIND_SUCCESS: (
                "bi-check-circle-fill"
            ),
            self.KIND_WARNING: (
                "bi-exclamation-triangle-fill"
            ),
            self.KIND_ERROR: (
                "bi-x-octagon-fill"
            ),
        }

        return classes.get(
            self.kind,
            "bi-bell-fill",
        )

    @property
    def text_class(self):
        classes = {
            self.KIND_INFO: (
                "text-primary"
            ),
            self.KIND_SUCCESS: (
                "text-success"
            ),
            self.KIND_WARNING: (
                "text-warning"
            ),
            self.KIND_ERROR: (
                "text-danger"
            ),
        }

        return classes.get(
            self.kind,
            "text-secondary",
        )

    def mark_as_read(self):
        """
        Marque cette notification comme lue.
        """

        if self.is_read:
            return False

        self.is_read = True

        self.read_at = (
            timezone.now()
        )

        self.save(
            update_fields=[
                "is_read",
                "read_at",
            ]
        )

        return True

    def __str__(self):
        return (
            f"{self.user.email} - "
            f"{self.title}"
        )


# ============================================================
# JOURNAL D'AUDIT
# ============================================================


class AuditLog(
    models.Model
):
    """
    Journal persistant des principaux
    événements fonctionnels et de sécurité.
    """

    CATEGORY_AUTH = "auth"
    CATEGORY_ACCOUNT = "account"
    CATEGORY_PREDICTION = "prediction"
    CATEGORY_BATCH = "batch"
    CATEGORY_NOTIFICATION = "notification"
    CATEGORY_SYSTEM = "system"

    CATEGORY_CHOICES = [
        (
            CATEGORY_AUTH,
            "Authentification",
        ),
        (
            CATEGORY_ACCOUNT,
            "Compte",
        ),
        (
            CATEGORY_PREDICTION,
            "Prédiction",
        ),
        (
            CATEGORY_BATCH,
            "Import CSV",
        ),
        (
            CATEGORY_NOTIFICATION,
            "Notification",
        ),
        (
            CATEGORY_SYSTEM,
            "Système",
        ),
    ]

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        verbose_name="Utilisateur",
    )

    actor_email = models.EmailField(
        blank=True,
        default="",
        verbose_name=(
            "E-mail de l'utilisateur"
        ),
    )

    event = models.CharField(
        max_length=100,
        db_index=True,
        verbose_name="Événement",
    )

    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        default=CATEGORY_SYSTEM,
        db_index=True,
        verbose_name="Catégorie",
    )

    description = models.TextField(
        verbose_name="Description",
    )

    object_type = models.CharField(
        max_length=80,
        blank=True,
        default="",
        verbose_name="Type d'objet",
    )

    object_id = models.CharField(
        max_length=80,
        blank=True,
        default="",
        verbose_name="Identifiant objet",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Métadonnées",
    )

    ip_address = (
        models.GenericIPAddressField(
            null=True,
            blank=True,
            verbose_name=(
                "Adresse IP"
            ),
        )
    )

    user_agent = models.CharField(
        max_length=500,
        blank=True,
        default="",
        verbose_name=(
            "Agent utilisateur"
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name="Date",
    )

    class Meta:
        ordering = [
            "-created_at",
            "-id",
        ]

        verbose_name = (
            "Événement d'audit"
        )

        verbose_name_plural = (
            "Journal d'audit"
        )

        indexes = [
            models.Index(
                fields=[
                    "actor",
                    "-created_at",
                ],
                name=(
                    "audit_actor_date_idx"
                ),
            ),
            models.Index(
                fields=[
                    "category",
                    "-created_at",
                ],
                name=(
                    "audit_category_date_idx"
                ),
            ),
        ]

    def __str__(self):
        actor = (
            self.actor_email
            or "Système"
        )

        return (
            f"{actor} - "
            f"{self.event}"
        )