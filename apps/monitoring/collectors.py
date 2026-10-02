from __future__ import annotations

from django.conf import settings
from django.db.models import (
    Avg,
    Count,
    Max,
)

from prometheus_client.core import (
    GaugeMetricFamily,
)


class PredictAIBusinessCollector:
    """
    Métriques métier PredictAI.

    Les métriques sont calculées depuis PostgreSQL
    au moment du scrape.

    Aucun label de haute cardinalité ni donnée
    personnelle n'est exporté.
    """

    def collect(self):

        # ====================================================
        # CONFIGURATION MODÈLE
        # ====================================================

        model_source = (
            GaugeMetricFamily(
                (
                    "predictai_model_"
                    "source_info"
                ),
                (
                    "Source actuellement "
                    "configurée pour le modèle."
                ),
                labels=[
                    "source",
                    "environment",
                ],
            )
        )

        model_source.add_metric(
            [
                str(
                    getattr(
                        settings,
                        "PREDICTAI_MODEL_SOURCE",
                        "unknown",
                    )
                ),
                str(
                    getattr(
                        settings,
                        "PREDICTAI_ENV",
                        "unknown",
                    )
                ),
            ],
            1,
        )

        yield model_source


        # ====================================================
        # ÉTAT DE COLLECTE
        # ====================================================

        collection_success = (
            GaugeMetricFamily(
                (
                    "predictai_business_"
                    "metrics_collection_success"
                ),
                (
                    "1 lorsque les métriques métier "
                    "ont été calculées correctement."
                ),
            )
        )


        try:
            from apps.accounts.models import (
                User,
            )

            from apps.mlops.models import (
                RetrainingJob,
            )

            from apps.notifications.models import (
                Notification,
            )

            from apps.predictions.models import (
                Prediction,
                PredictionBatch,
            )


            # =================================================
            # UTILISATEURS ACTIFS
            # =================================================

            active_users = (
                GaugeMetricFamily(
                    (
                        "predictai_business_"
                        "active_users_count"
                    ),
                    (
                        "Nombre de comptes "
                        "utilisateur actifs."
                    ),
                )
            )

            active_users.add_metric(
                [],
                User.objects.filter(
                    is_active=True
                ).count(),
            )

            yield active_users


            # =================================================
            # PRÉDICTIONS TOTAL
            # =================================================

            predictions_count = (
                GaugeMetricFamily(
                    (
                        "predictai_business_"
                        "predictions_count"
                    ),
                    (
                        "Nombre total de "
                        "prédictions enregistrées."
                    ),
                )
            )

            predictions_count.add_metric(
                [],
                Prediction.objects.count(),
            )

            yield predictions_count


            # =================================================
            # PROBABILITÉ MOYENNE
            # =================================================

            probability = (
                Prediction.objects.aggregate(
                    average=Avg(
                        "churn_probability"
                    )
                )[
                    "average"
                ]
                or 0
            )

            average_probability = (
                GaugeMetricFamily(
                    (
                        "predictai_business_"
                        "average_churn_probability"
                    ),
                    (
                        "Probabilité moyenne "
                        "de churn enregistrée."
                    ),
                )
            )

            average_probability.add_metric(
                [],
                float(
                    probability
                ),
            )

            yield average_probability


            # =================================================
            # DERNIÈRE PRÉDICTION
            # =================================================

            last_prediction = (
                Prediction.objects.aggregate(
                    latest=Max(
                        "created_at"
                    )
                )[
                    "latest"
                ]
            )

            last_prediction_metric = (
                GaugeMetricFamily(
                    (
                        "predictai_business_"
                        "last_prediction_timestamp_seconds"
                    ),
                    (
                        "Timestamp Unix de la "
                        "dernière prédiction."
                    ),
                )
            )

            last_prediction_metric.add_metric(
                [],
                (
                    last_prediction.timestamp()
                    if last_prediction
                    else 0
                ),
            )

            yield last_prediction_metric


            # =================================================
            # RISQUES
            # =================================================

            risk_metric = (
                GaugeMetricFamily(
                    (
                        "predictai_business_"
                        "prediction_risk_count"
                    ),
                    (
                        "Nombre de prédictions "
                        "par niveau de risque."
                    ),
                    labels=[
                        "risk_level",
                    ],
                )
            )

            risk_counts = {
                item[
                    "risk_level"
                ]: item[
                    "total"
                ]
                for item
                in (
                    Prediction.objects
                    .values(
                        "risk_level"
                    )
                    .annotate(
                        total=Count(
                            "id"
                        )
                    )
                )
            }

            for risk_level in (
                "low",
                "medium",
                "high",
            ):
                risk_metric.add_metric(
                    [
                        risk_level
                    ],
                    risk_counts.get(
                        risk_level,
                        0,
                    ),
                )

            yield risk_metric


            # =================================================
            # DÉCISION
            # =================================================

            decision_metric = (
                GaugeMetricFamily(
                    (
                        "predictai_business_"
                        "prediction_decision_count"
                    ),
                    (
                        "Nombre de prédictions "
                        "par décision."
                    ),
                    labels=[
                        "decision",
                    ],
                )
            )

            decision_counts = {
                item[
                    "prediction"
                ]: item[
                    "total"
                ]
                for item
                in (
                    Prediction.objects
                    .values(
                        "prediction"
                    )
                    .annotate(
                        total=Count(
                            "id"
                        )
                    )
                )
            }

            decision_metric.add_metric(
                [
                    "stay"
                ],
                decision_counts.get(
                    0,
                    0,
                ),
            )

            decision_metric.add_metric(
                [
                    "churn"
                ],
                decision_counts.get(
                    1,
                    0,
                ),
            )

            yield decision_metric


            # =================================================
            # SOURCE MANUAL / BATCH
            # =================================================

            source_metric = (
                GaugeMetricFamily(
                    (
                        "predictai_business_"
                        "prediction_source_count"
                    ),
                    (
                        "Nombre de prédictions "
                        "par source."
                    ),
                    labels=[
                        "source",
                    ],
                )
            )

            manual_count = (
                Prediction.objects.filter(
                    batch__isnull=True
                ).count()
            )

            batch_count = (
                Prediction.objects.filter(
                    batch__isnull=False
                ).count()
            )

            source_metric.add_metric(
                [
                    "manual"
                ],
                manual_count,
            )

            source_metric.add_metric(
                [
                    "batch"
                ],
                batch_count,
            )

            yield source_metric


            # =================================================
            # BATCHS
            # =================================================

            batch_metric = (
                GaugeMetricFamily(
                    (
                        "predictai_business_"
                        "batches_count"
                    ),
                    (
                        "Nombre de Batchs "
                        "par statut."
                    ),
                    labels=[
                        "status",
                    ],
                )
            )

            batch_statuses = {
                item[
                    "status"
                ]: item[
                    "total"
                ]
                for item
                in (
                    PredictionBatch.objects
                    .values(
                        "status"
                    )
                    .annotate(
                        total=Count(
                            "id"
                        )
                    )
                )
            }

            for status in (
                "pending",
                "processing",
                "completed",
                "failed",
            ):
                batch_metric.add_metric(
                    [
                        status
                    ],
                    batch_statuses.get(
                        status,
                        0,
                    ),
                )

            yield batch_metric


            # =================================================
            # NOTIFICATIONS
            # =================================================

            notifications_metric = (
                GaugeMetricFamily(
                    (
                        "predictai_business_"
                        "unread_notifications_count"
                    ),
                    (
                        "Nombre total de "
                        "notifications non lues."
                    ),
                )
            )

            notifications_metric.add_metric(
                [],
                (
                    Notification.objects
                    .filter(
                        is_read=False
                    )
                    .count()
                ),
            )

            yield notifications_metric


            # =================================================
            # RETRAINING
            # =================================================

            retraining_metric = (
                GaugeMetricFamily(
                    (
                        "predictai_business_"
                        "retraining_jobs_count"
                    ),
                    (
                        "Nombre de jobs "
                        "MLOps par statut."
                    ),
                    labels=[
                        "status",
                    ],
                )
            )

            retraining_statuses = {
                item[
                    "status"
                ]: item[
                    "total"
                ]
                for item
                in (
                    RetrainingJob.objects
                    .values(
                        "status"
                    )
                    .annotate(
                        total=Count(
                            "id"
                        )
                    )
                )
            }

            for status in (
                "pending",
                "running",
                "succeeded",
                "failed",
            ):
                retraining_metric.add_metric(
                    [
                        status
                    ],
                    retraining_statuses.get(
                        status,
                        0,
                    ),
                )

            yield retraining_metric


            collection_success.add_metric(
                [],
                1,
            )

        except Exception:

            collection_success.add_metric(
                [],
                0,
            )


        yield collection_success