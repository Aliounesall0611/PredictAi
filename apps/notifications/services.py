from __future__ import annotations

from ipaddress import ip_address
from typing import Any

from django.db import (
    IntegrityError,
    transaction,
)
from django.urls import reverse
from django.utils import timezone

from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)

from .models import (
    AuditLog,
    Notification,
)


# ============================================================
# INFORMATIONS REQUÊTE
# ============================================================


def _get_request_ip(
    request,
) -> str | None:
    """
    On utilise REMOTE_ADDR plutôt qu'un
    X-Forwarded-For arbitraire fourni
    directement par le client.

    La configuration du proxy sera traitée
    pendant la phase déploiement.
    """

    if request is None:
        return None

    raw_ip = (
        request.META.get(
            "REMOTE_ADDR"
        )
    )

    if not raw_ip:
        return None

    try:
        return str(
            ip_address(
                raw_ip
            )
        )

    except ValueError:
        return None


def _get_user_agent(
    request,
) -> str:
    if request is None:
        return ""

    return str(
        request.META.get(
            "HTTP_USER_AGENT",
            "",
        )
        or ""
    )[:500]


# ============================================================
# AUDIT
# ============================================================


def create_audit_log(
    *,
    actor=None,
    event: str,
    category: str,
    description: str,
    object_type: str = "",
    object_id: Any = "",
    metadata: dict | None = None,
    request=None,
) -> AuditLog:
    """
    Enregistre un événement d'audit.

    La fonction ne stocke pas de mot de passe,
    token, secret ou contenu sensible brut.
    """

    authenticated_actor = None

    if (
        actor is not None
        and getattr(
            actor,
            "is_authenticated",
            False,
        )
    ):
        authenticated_actor = actor

    actor_email = ""

    if authenticated_actor is not None:
        actor_email = str(
            getattr(
                authenticated_actor,
                "email",
                "",
            )
            or ""
        )

    return (
        AuditLog.objects.create(
            actor=authenticated_actor,
            actor_email=(
                actor_email
            ),
            event=str(
                event
            )[:100],
            category=category,
            description=(
                str(
                    description
                )
            ),
            object_type=(
                str(
                    object_type
                    or ""
                )[:80]
            ),
            object_id=(
                str(
                    object_id
                    or ""
                )[:80]
            ),
            metadata=(
                dict(
                    metadata
                    or {}
                )
            ),
            ip_address=(
                _get_request_ip(
                    request
                )
            ),
            user_agent=(
                _get_user_agent(
                    request
                )
            ),
        )
    )


# ============================================================
# CRÉATION NOTIFICATION
# ============================================================


def create_notification(
    *,
    user,
    kind: str,
    title: str,
    message: str,
    url: str = "",
    dedupe_key: str = "",
) -> tuple[
    Notification,
    bool,
]:
    """
    Crée une notification.

    dedupe_key empêche la création de
    notifications identiques lors d'un
    retry Celery ou d'un traitement
    idempotent.
    """

    clean_key = str(
        dedupe_key
        or ""
    )[:255]

    defaults = {
        "kind": kind,
        "title": (
            str(
                title
            )[:160]
        ),
        "message": str(
            message
        ),
        "url": (
            str(
                url
                or ""
            )[:500]
        ),
    }

    if not clean_key:
        notification = (
            Notification.objects.create(
                user=user,
                dedupe_key="",
                **defaults,
            )
        )

        return (
            notification,
            True,
        )

    try:
        with transaction.atomic():
            (
                notification,
                created,
            ) = (
                Notification.objects
                .get_or_create(
                    user=user,
                    dedupe_key=(
                        clean_key
                    ),
                    defaults=defaults,
                )
            )

            return (
                notification,
                created,
            )

    except IntegrityError:
        notification = (
            Notification.objects.get(
                user=user,
                dedupe_key=clean_key,
            )
        )

        return (
            notification,
            False,
        )


# ============================================================
# LECTURE NOTIFICATIONS
# ============================================================


def mark_notification_read(
    *,
    notification: Notification,
) -> bool:
    return (
        notification.mark_as_read()
    )


def mark_all_notifications_read(
    *,
    user,
) -> int:
    """
    Marque toutes les notifications non lues
    d'un utilisateur en une requête SQL.
    """

    return (
        Notification.objects
        .filter(
            user=user,
            is_read=False,
        )
        .update(
            is_read=True,
            read_at=timezone.now(),
        )
    )


def get_unread_notification_count(
    *,
    user,
) -> int:
    if not getattr(
        user,
        "is_authenticated",
        False,
    ):
        return 0

    return (
        Notification.objects
        .filter(
            user=user,
            is_read=False,
        )
        .count()
    )


def get_recent_notifications(
    *,
    user,
    limit: int = 5,
):
    """
    Retourne les notifications non lues
    les plus récentes pour la cloche
    de navigation.

    Les notifications déjà lues restent
    consultables dans le centre complet
    /notifications/.
    """

    if not getattr(
        user,
        "is_authenticated",
        False,
    ):
        return (
            Notification.objects.none()
        )

    return (
        Notification.objects
        .filter(
            user=user,
            is_read=False,
        )
        .order_by(
            "-created_at",
            "-id",
        )[:limit]
    )

# ============================================================
# NOTIFICATION PRÉDICTION À RISQUE ÉLEVÉ
# ============================================================


def notify_high_risk_prediction(
    *,
    prediction: Prediction,
):
    """
    Les prédictions individuelles à risque
    élevé produisent une notification.

    Les prédictions d'un Batch ne passent pas
    ici afin d'éviter jusqu'à 1000 notifications
    pour un seul fichier.
    """

    if (
        prediction.risk_level
        != Prediction.RISK_HIGH
    ):
        return None

    url = reverse(
        "predictions:detail",
        kwargs={
            "pk": prediction.pk,
        },
    )

    return create_notification(
        user=prediction.user,
        kind=(
            Notification
            .KIND_WARNING
        ),
        title=(
            "Client à risque élevé"
        ),
        message=(
            "Une prédiction individuelle "
            f"présente un risque de churn de "
            f"{prediction.probability_percent}%."
        ),
        url=url,
        dedupe_key=(
            "prediction-high-risk:"
            f"{prediction.pk}"
        ),
    )


# ============================================================
# NOTIFICATIONS BATCH
# ============================================================


def notify_batch_status(
    *,
    batch: PredictionBatch,
):
    """
    Notification uniquement lorsque le Batch
    atteint un état final.
    """

    url = reverse(
        "predictions:batch_detail",
        kwargs={
            "pk": batch.pk,
        },
    )

    if (
        batch.status
        == PredictionBatch
        .STATUS_COMPLETED
    ):
        return create_notification(
            user=batch.user,
            kind=(
                Notification
                .KIND_SUCCESS
            ),
            title=(
                "Import CSV terminé"
            ),
            message=(
                f"{batch.original_filename} "
                "a été analysé. "
                f"{batch.successful_rows} "
                "ligne(s) traitée(s), "
                f"{batch.churn_count} "
                "départ(s) probable(s)."
            ),
            url=url,
            dedupe_key=(
                "batch-completed:"
                f"{batch.pk}"
            ),
        )

    if (
        batch.status
        == PredictionBatch
        .STATUS_FAILED
    ):
        return create_notification(
            user=batch.user,
            kind=(
                Notification
                .KIND_ERROR
            ),
            title=(
                "Échec de l'import CSV"
            ),
            message=(
                f"Le traitement de "
                f"{batch.original_filename} "
                "n'a pas pu être terminé."
            ),
            url=url,
            dedupe_key=(
                "batch-failed:"
                f"{batch.pk}"
            ),
        )

    return None