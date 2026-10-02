import pytest

from django.core.cache import cache
from django.urls import reverse


# ============================================================
# LIVENESS
# ============================================================


@pytest.mark.django_db
def test_liveness_endpoint(
    client,
):
    response = client.get(
        reverse(
            "health_live"
        )
    )

    assert (
        response.status_code
        == 200
    )

    payload = (
        response.json()
    )

    assert (
        payload[
            "status"
        ]
        == "ok"
    )

    assert (
        payload[
            "service"
        ]
        == "PredictAI"
    )


def test_liveness_is_not_cached(
    client,
):
    response = client.get(
        reverse(
            "health_live"
        )
    )

    assert (
        "no-store"
        in response[
            "Cache-Control"
        ]
    )


# ============================================================
# READINESS
# ============================================================


@pytest.mark.django_db
def test_readiness_endpoint(
    client,
):
    response = client.get(
        reverse(
            "health_ready"
        )
    )

    assert (
        response.status_code
        == 200
    )

    payload = (
        response.json()
    )

    assert (
        payload[
            "status"
        ]
        == "ready"
    )

    assert (
        payload[
            "checks"
        ][
            "database"
        ]
        is True
    )

    assert (
        payload[
            "checks"
        ][
            "cache"
        ]
        is True
    )


@pytest.mark.django_db
def test_readiness_does_not_leave_cache_key(
    client,
):
    before = (
        "health-test-value"
    )

    cache.set(
        before,
        "keep",
        timeout=30,
    )

    response = client.get(
        reverse(
            "health_ready"
        )
    )

    assert (
        response.status_code
        == 200
    )

    assert (
        cache.get(
            before
        )
        == "keep"
    )


@pytest.mark.django_db
def test_health_endpoints_do_not_require_login(
    client,
):
    live = client.get(
        reverse(
            "health_live"
        )
    )

    ready = client.get(
        reverse(
            "health_ready"
        )
    )

    assert (
        live.status_code
        == 200
    )

    assert (
        ready.status_code
        == 200
    )