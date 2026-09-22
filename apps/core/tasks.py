from celery import shared_task


@shared_task
def celery_health_check():
    """
    Petite tâche utilisée pour vérifier que
    Django, Redis et Celery communiquent correctement.
    """

    return {
        "status": "ok",
        "service": "celery",
    }
