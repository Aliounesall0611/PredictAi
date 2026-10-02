from django.conf import settings

from config.celery import app


# ============================================================
# CONFIGURATION CELERY BEAT
# ============================================================


def test_celery_beat_schedule_exists():
    """
    Vérifie que la configuration
    Celery Beat existe.
    """

    assert hasattr(
        settings,
        "CELERY_BEAT_SCHEDULE",
    )

    assert (
        settings.CELERY_BEAT_SCHEDULE
    )


# ============================================================
# RÉCUPÉRATION DES BATCHS BLOQUÉS
# ============================================================


def test_stale_batch_recovery_is_scheduled():
    """
    Vérifie que la récupération des Batchs
    bloqués est planifiée.
    """

    schedule = (
        settings.CELERY_BEAT_SCHEDULE
    )

    assert (
        "recover-stale-prediction-batches"
        in schedule
    )

    task_config = schedule[
        "recover-stale-prediction-batches"
    ]

    assert (
        task_config[
            "task"
        ]
        == (
            "predictions."
            "recover_stale_batches"
        )
    )

    assert (
        task_config[
            "schedule"
        ]
        == 300.0
    )

    assert (
        task_config[
            "kwargs"
        ][
            "stale_minutes"
        ]
        == 10
    )


# ============================================================
# NETTOYAGE DES CSV
# ============================================================


def test_batch_file_cleanup_is_scheduled():
    """
    Vérifie que le nettoyage automatique
    des anciens CSV est planifié.
    """

    schedule = (
        settings.CELERY_BEAT_SCHEDULE
    )

    assert (
        "cleanup-old-prediction-batch-files"
        in schedule
    )

    task_config = schedule[
        "cleanup-old-prediction-batch-files"
    ]

    assert (
        task_config[
            "task"
        ]
        == (
            "predictions."
            "cleanup_old_batch_files"
        )
    )

    assert (
        task_config[
            "kwargs"
        ][
            "retention_days"
        ]
        == 7
    )

    assert (
        task_config[
            "schedule"
        ]
        is not None
    )


# ============================================================
# ENREGISTREMENT DES TÂCHES CELERY
# ============================================================


def test_maintenance_tasks_are_registered():
    """
    Vérifie que Celery a bien découvert
    les deux tâches de maintenance.
    """

    app.autodiscover_tasks(
        force=True
    )

    assert (
        "predictions."
        "recover_stale_batches"
        in app.tasks
    )

    assert (
        "predictions."
        "cleanup_old_batch_files"
        in app.tasks
    )


# ============================================================
# FUSEAU HORAIRE
# ============================================================


def test_celery_uses_django_timezone():
    """
    Celery Beat doit utiliser le même
    fuseau horaire que Django.
    """

    assert (
        settings.CELERY_TIMEZONE
        == settings.TIME_ZONE
    )