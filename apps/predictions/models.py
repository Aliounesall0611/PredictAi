from django.conf import settings
from django.core.validators import (
    MaxValueValidator,
    MinValueValidator,
)
from django.db import models


class PredictionBatch(models.Model):
    """
    Représente un lot de prédictions réalisé
    à partir d'un fichier CSV.
    """

    STATUS_PENDING = "pending"
    STATUS_PROCESSING = "processing"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"

    STATUS_CHOICES = [
        (
            STATUS_PENDING,
            "En attente",
        ),
        (
            STATUS_PROCESSING,
            "En cours",
        ),
        (
            STATUS_COMPLETED,
            "Terminé",
        ),
        (
            STATUS_FAILED,
            "Échec",
        ),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="prediction_batches",
        verbose_name="Utilisateur",
    )

    original_filename = models.CharField(
        max_length=255,
        verbose_name="Nom du fichier",
    )

    source_file = models.FileField(
        upload_to=(
            "prediction_batches/"
            "%Y/%m/%d/"
        ),
        blank=True,
        default="",
        verbose_name="Fichier CSV source",
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
        verbose_name="Statut",
    )

    total_rows = models.PositiveIntegerField(
        default=0,
        verbose_name="Nombre total de lignes",
    )

    successful_rows = models.PositiveIntegerField(
        default=0,
        verbose_name="Lignes traitées",
    )

    failed_rows = models.PositiveIntegerField(
        default=0,
        verbose_name="Lignes en erreur",
    )

    churn_count = models.PositiveIntegerField(
        default=0,
        verbose_name="Départs probables",
    )

    no_churn_count = models.PositiveIntegerField(
        default=0,
        verbose_name=(
            "Clients susceptibles de rester"
        ),
    )

    low_risk_count = models.PositiveIntegerField(
        default=0,
        verbose_name="Risques faibles",
    )

    medium_risk_count = (
        models.PositiveIntegerField(
            default=0,
            verbose_name="Risques modérés",
        )
    )

    high_risk_count = models.PositiveIntegerField(
        default=0,
        verbose_name="Risques élevés",
    )

    error_message = models.TextField(
        blank=True,
        verbose_name="Message d'erreur",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name="Date de création",
    )

    # ======================================================
    # DERNIÈRE ACTIVITÉ
    # ======================================================

    last_activity_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name="Dernière activité",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Date de fin",
    )

    class Meta:
        ordering = [
            "-created_at",
        ]

        verbose_name = (
            "Lot de prédictions"
        )

        verbose_name_plural = (
            "Lots de prédictions"
        )

        indexes = [
            models.Index(
                fields=[
                    "user",
                    "-created_at",
                ],
                name="batch_user_date_idx",
            ),
        ]

    # ======================================================
    # PROGRESSION
    # ======================================================

    @property
    def processed_rows(self):
        return (
            self.successful_rows
            + self.failed_rows
        )

    @property
    def progress_percent(self):
        if self.total_rows == 0:
            return 0.0

        return round(
            (
                self.processed_rows
                / self.total_rows
            )
            * 100,
            2,
        )

    # ======================================================
    # ÉTAT FINAL
    # ======================================================

    @property
    def is_finished(self):
        return (
            self.status
            in {
                self.STATUS_COMPLETED,
                self.STATUS_FAILED,
            }
        )

    # ======================================================
    # STATISTIQUES
    # ======================================================

    @property
    def churn_rate(self):
        if self.successful_rows == 0:
            return 0.0

        return round(
            (
                self.churn_count
                / self.successful_rows
            )
            * 100,
            2,
        )

    @property
    def success_rate(self):
        if self.total_rows == 0:
            return 0.0

        return round(
            (
                self.successful_rows
                / self.total_rows
            )
            * 100,
            2,
        )

    @property
    def low_risk_percent(self):
        if self.successful_rows == 0:
            return 0.0

        return round(
            (
                self.low_risk_count
                / self.successful_rows
            )
            * 100,
            2,
        )

    @property
    def medium_risk_percent(self):
        if self.successful_rows == 0:
            return 0.0

        return round(
            (
                self.medium_risk_count
                / self.successful_rows
            )
            * 100,
            2,
        )

    @property
    def high_risk_percent(self):
        if self.successful_rows == 0:
            return 0.0

        return round(
            (
                self.high_risk_count
                / self.successful_rows
            )
            * 100,
            2,
        )

    # ======================================================
    # AFFICHAGE
    # ======================================================

    @property
    def status_badge_class(self):
        classes = {
            self.STATUS_PENDING: (
                "text-bg-secondary"
            ),
            self.STATUS_PROCESSING: (
                "text-bg-primary"
            ),
            self.STATUS_COMPLETED: (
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

    def __str__(self):
        return (
            f"{self.original_filename} - "
            f"{self.user.email} - "
            f"{self.get_status_display()}"
        )


class Prediction(models.Model):
    """
    Représente une prédiction de churn
    effectuée par un utilisateur PredictAI.
    """

    RISK_LOW = "low"
    RISK_MEDIUM = "medium"
    RISK_HIGH = "high"

    RISK_LEVEL_CHOICES = [
        (
            RISK_LOW,
            "Risque faible",
        ),
        (
            RISK_MEDIUM,
            "Risque modéré",
        ),
        (
            RISK_HIGH,
            "Risque élevé",
        ),
    ]

    PREDICTION_NO_CHURN = 0
    PREDICTION_CHURN = 1

    PREDICTION_CHOICES = [
        (
            PREDICTION_NO_CHURN,
            "Pas de churn",
        ),
        (
            PREDICTION_CHURN,
            "Churn",
        ),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="predictions",
        verbose_name="Utilisateur",
    )

    batch = models.ForeignKey(
        PredictionBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="predictions",
        verbose_name="Lot de prédictions",
    )

    input_data = models.JSONField(
        verbose_name="Données du client",
    )

    # ======================================================
    # EXPLICATION SHAP
    # ======================================================
    #
    # default=dict garantit la compatibilité
    # avec les anciennes prédictions déjà
    # présentes en base de données.
    # ======================================================

    explanation = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Explication SHAP",
    )

    prediction = (
        models.PositiveSmallIntegerField(
            choices=PREDICTION_CHOICES,
            verbose_name="Prédiction",
        )
    )

    prediction_label = models.CharField(
        max_length=20,
        verbose_name=(
            "Libellé de la prédiction"
        ),
    )

    churn_probability = models.FloatField(
        validators=[
            MinValueValidator(
                0.0
            ),
            MaxValueValidator(
                1.0
            ),
        ],
        verbose_name=(
            "Probabilité de churn"
        ),
    )

    risk_level = models.CharField(
        max_length=10,
        choices=RISK_LEVEL_CHOICES,
        verbose_name="Niveau de risque",
    )

    threshold = models.FloatField(
        validators=[
            MinValueValidator(
                0.0
            ),
            MaxValueValidator(
                1.0
            ),
        ],
        verbose_name="Seuil de décision",
    )

    model_name = models.CharField(
        max_length=100,
        verbose_name="Nom du modèle",
    )

    model_version = models.CharField(
        max_length=50,
        verbose_name="Version du modèle",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name="Date de création",
    )

    class Meta:
        ordering = [
            "-created_at",
        ]

        verbose_name = "Prédiction"

        verbose_name_plural = (
            "Prédictions"
        )

        indexes = [
            models.Index(
                fields=[
                    "user",
                    "-created_at",
                ],
                name=(
                    "prediction_user_date_idx"
                ),
            ),
        ]

    # ======================================================
    # EXPLICATION
    # ======================================================

    @property
    def has_explanation(self):
        """
        Indique si la prédiction possède
        une explication SHAP exploitable.
        """

        if not isinstance(
            self.explanation,
            dict,
        ):
            return False

        return bool(
            self.explanation.get(
                "top_factors"
            )
        )

    @property
    def explanation_top_factors(self):
        """
        Retourne les principaux facteurs
        enregistrés avec la prédiction.
        """

        if not isinstance(
            self.explanation,
            dict,
        ):
            return []

        factors = self.explanation.get(
            "top_factors",
            [],
        )

        if not isinstance(
            factors,
            list,
        ):
            return []

        return factors

    # ======================================================
    # PROBABILITÉ
    # ======================================================

    @property
    def probability_percent(self):
        return round(
            self.churn_probability
            * 100,
            2,
        )

    # ======================================================
    # RISQUE
    # ======================================================

    @property
    def risk_badge_class(self):
        classes = {
            self.RISK_LOW: (
                "text-bg-success"
            ),
            self.RISK_MEDIUM: (
                "text-bg-warning"
            ),
            self.RISK_HIGH: (
                "text-bg-danger"
            ),
        }

        return classes.get(
            self.risk_level,
            "text-bg-secondary",
        )

    # ======================================================
    # AFFICHAGE DE LA PRÉDICTION
    # ======================================================

    @property
    def prediction_display_fr(self):
        if (
            self.prediction
            == self.PREDICTION_CHURN
        ):
            return "Départ probable"

        return (
            "Client susceptible de rester"
        )

    @property
    def prediction_badge_class(self):
        if (
            self.prediction
            == self.PREDICTION_CHURN
        ):
            return "text-bg-danger"

        return "text-bg-success"

    def __str__(self):
        return (
            f"{self.user.email} - "
            f"{self.prediction_label} - "
            f"{self.churn_probability:.2%}"
        )