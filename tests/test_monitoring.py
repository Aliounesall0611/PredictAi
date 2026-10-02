import pytest

from django.urls import reverse

from apps.accounts.models import (
    User,
)


# ============================================================
# ENDPOINT
# ============================================================


@pytest.mark.django_db
def test_metrics_endpoint_loads(
    client,
):
    response = client.get(
        reverse(
            "monitoring:metrics"
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        "text/plain"
        in response[
            "Content-Type"
        ]
    )


# ============================================================
# BUSINESS METRICS
# ============================================================


@pytest.mark.django_db
def test_metrics_contains_predictai_business_metrics(
    client,
):
    response = client.get(
        reverse(
            "monitoring:metrics"
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        "predictai_business_predictions_count"
        in content
    )

    assert (
        "predictai_business_prediction_risk_count"
        in content
    )

    assert (
        "predictai_business_batches_count"
        in content
    )

    assert (
        "predictai_business_retraining_jobs_count"
        in content
    )


# ============================================================
# PAS DE PII
# ============================================================


@pytest.mark.django_db
def test_metrics_does_not_expose_user_email(
    client,
):
    email = (
        "private-metrics@test.com"
    )

    User.objects.create_user(
        email=email,
        password=(
            "StrongPass123!"
        ),
    )

    response = client.get(
        reverse(
            "monitoring:metrics"
        )
    )

    content = (
        response.content.decode(
            "utf-8"
        )
    )

    assert (
        email
        not in content
    )


# ============================================================
# CACHE
# ============================================================


@pytest.mark.django_db
def test_metrics_are_not_cached(
    client,
):
    response = client.get(
        reverse(
            "monitoring:metrics"
        )
    )

    assert (
        "no-store"
        in response[
            "Cache-Control"
        ]
    )


# ============================================================
# CONFIG
# ============================================================


def test_prometheus_namespace(
    settings,
):
    assert (
        settings
        .PROMETHEUS_METRIC_NAMESPACE
        == "predictai"
    )


def test_celery_events_are_enabled(
    settings,
):
    assert (
        settings
        .CELERY_WORKER_SEND_TASK_EVENTS
        is True
    )

    assert (
        settings
        .CELERY_TASK_SEND_SENT_EVENT
        is True
    )


def test_database_is_instrumented(
    settings,
):
    assert (
        settings
        .DATABASES[
            "default"
        ][
            "ENGINE"
        ]
        == (
            "django_prometheus."
            "db.backends."
            "postgresql"
        )
    )


def test_cache_is_instrumented(
    settings,
):
    backend = (
        settings
        .CACHES[
            "default"
        ][
            "BACKEND"
        ]
    )

    assert (
        backend.startswith(
            "django_prometheus."
        )
    )