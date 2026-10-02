import logging
from datetime import timedelta

from celery import shared_task
from django.db.models import Q
from django.utils import timezone

from .batch_services import (
    BatchProcessingError,
    BatchRetryableError,
    delete_batch_source_file,
    mark_batch_failed,
    prepare_stale_batch_for_recovery,
    process_batch,
)
from .models import PredictionBatch


logger = logging.getLogger(
    __name__
)


# ============================================================
# CONFIGURATION
# ============================================================


MAX_BATCH_RETRIES = 3

DEFAULT_STALE_MINUTES = 10

DEFAULT_SOURCE_RETENTION_DAYS = 7


# ============================================================
# TÂCHE PRINCIPALE
# ============================================================


@shared_task(
    bind=True,
    name="predictions.process_batch",
    max_retries=MAX_BATCH_RETRIES,
)
def process_batch_task(
    self,
    batch_id,
):
    """
    Traite un Batch PredictAI
    avec Celery.
    """

    retry_number = (
        self.request.retries
        or 0
    )

    logger.info(
        (
            "Début du traitement Celery "
            "du Batch %s "
            "(tentative %s/%s)."
        ),
        batch_id,
        retry_number + 1,
        MAX_BATCH_RETRIES + 1,
    )

    try:
        batch = process_batch(
            batch_id=batch_id,
        )

    # ======================================================
    # ERREUR TEMPORAIRE
    # ======================================================

    except BatchRetryableError as exc:
        logger.warning(
            (
                "Erreur temporaire pendant "
                "le Batch %s : %s"
            ),
            batch_id,
            exc,
        )

        if (
            retry_number
            >= MAX_BATCH_RETRIES
        ):
            try:
                batch = (
                    PredictionBatch.objects
                    .get(
                        pk=batch_id
                    )
                )

            except (
                PredictionBatch
                .DoesNotExist
            ):
                pass

            else:
                mark_batch_failed(
                    batch,
                    (
                        "Le traitement a échoué "
                        "après plusieurs "
                        "tentatives automatiques. "
                        f"Dernière erreur : {exc}"
                    ),
                )

            logger.exception(
                (
                    "Échec définitif du "
                    "Batch %s après %s "
                    "tentatives."
                ),
                batch_id,
                MAX_BATCH_RETRIES + 1,
            )

            raise

        countdown = (
            2 ** (
                retry_number + 1
            )
        )

        logger.info(
            (
                "Nouvelle tentative du "
                "Batch %s dans %s seconde(s)."
            ),
            batch_id,
            countdown,
        )

        raise self.retry(
            exc=exc,
            countdown=countdown,
        )

    # ======================================================
    # ERREUR PERMANENTE
    # ======================================================

    except BatchProcessingError:
        logger.exception(
            (
                "Échec permanent du "
                "Batch %s."
            ),
            batch_id,
        )

        raise

    # ======================================================
    # SUCCÈS
    # ======================================================

    logger.info(
        (
            "Fin du traitement Celery "
            "du Batch %s avec statut %s."
        ),
        batch.pk,
        batch.status,
    )

    return {
        "batch_id": (
            batch.pk
        ),
        "status": (
            batch.status
        ),
        "total_rows": (
            batch.total_rows
        ),
        "successful_rows": (
            batch.successful_rows
        ),
        "failed_rows": (
            batch.failed_rows
        ),
    }


# ============================================================
# RÉCUPÉRATION DES BATCHS BLOQUÉS
# ============================================================


@shared_task(
    name=(
        "predictions."
        "recover_stale_batches"
    )
)
def recover_stale_batches_task(
    stale_minutes=(
        DEFAULT_STALE_MINUTES
    ),
):
    """
    Recherche les Batchs qui sont restés
    PENDING ou PROCESSING sans activité
    pendant trop longtemps.

    Ils sont remis en attente puis
    réenvoyés à Celery.
    """

    stale_minutes = max(
        int(
            stale_minutes
        ),
        1,
    )

    now = timezone.now()

    stale_before = (
        now
        - timedelta(
            minutes=stale_minutes
        )
    )

    # --------------------------------------------------------
    # CANDIDATS
    # --------------------------------------------------------

    candidates = (
        PredictionBatch.objects
        .filter(
            status__in=[
                PredictionBatch
                .STATUS_PENDING,
                PredictionBatch
                .STATUS_PROCESSING,
            ]
        )
        .filter(
            Q(
                last_activity_at__lte=(
                    stale_before
                )
            )
            |
            (
                Q(
                    last_activity_at__isnull=True
                )
                &
                Q(
                    created_at__lte=(
                        stale_before
                    )
                )
            )
        )
        .values_list(
            "pk",
            flat=True,
        )
    )

    candidate_ids = list(
        candidates
    )

    recovered = 0

    skipped = 0

    # --------------------------------------------------------
    # REPRISE
    # --------------------------------------------------------

    for batch_id in candidate_ids:
        batch = (
            prepare_stale_batch_for_recovery(
                batch_id=batch_id,
                stale_before=(
                    stale_before
                ),
            )
        )

        if batch is None:
            skipped += 1
            continue

        try:
            process_batch_task.delay(
                batch.pk
            )

        except Exception:
            logger.exception(
                (
                    "Impossible de replanifier "
                    "le Batch bloqué %s."
                ),
                batch.pk,
            )

            # Il reste PENDING.
            # Une exécution ultérieure de
            # maintenance pourra le reprendre.
            continue

        recovered += 1

        logger.warning(
            (
                "Batch %s récupéré "
                "automatiquement."
            ),
            batch.pk,
        )

    return {
        "candidates": len(
            candidate_ids
        ),
        "recovered": recovered,
        "skipped": skipped,
    }


# ============================================================
# NETTOYAGE DES CSV SOURCES
# ============================================================


@shared_task(
    name=(
        "predictions."
        "cleanup_old_batch_files"
    )
)
def cleanup_old_batch_files_task(
    retention_days=(
        DEFAULT_SOURCE_RETENTION_DAYS
    ),
):
    """
    Supprime les CSV sources des anciens
    Batchs terminés.

    Les PredictionBatch et Prediction
    restent dans PostgreSQL.

    Par défaut :
    conservation du fichier pendant 7 jours.
    """

    retention_days = max(
        int(
            retention_days
        ),
        1,
    )

    cutoff = (
        timezone.now()
        - timedelta(
            days=retention_days
        )
    )

    batches = (
        PredictionBatch.objects
        .filter(
            status__in=[
                PredictionBatch
                .STATUS_COMPLETED,
                PredictionBatch
                .STATUS_FAILED,
            ],
            completed_at__lte=(
                cutoff
            ),
        )
        .exclude(
            source_file=""
        )
    )

    deleted_files = 0

    errors = 0

    for batch in batches.iterator():
        try:
            deleted = (
                delete_batch_source_file(
                    batch
                )
            )

        except Exception:
            errors += 1

            logger.exception(
                (
                    "Impossible de supprimer "
                    "le CSV source du "
                    "Batch %s."
                ),
                batch.pk,
            )

            continue

        if deleted:
            deleted_files += 1

    return {
        "deleted_files": (
            deleted_files
        ),
        "errors": errors,
        "retention_days": (
            retention_days
        ),
    }