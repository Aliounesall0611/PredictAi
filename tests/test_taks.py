from apps.core.tasks import celery_health_check


def test_celery_health_check_task():
    result = celery_health_check.run()

    assert result == {
        "status": "ok",
        "service": "celery",
    }