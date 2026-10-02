from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse


# ============================================================
# SECURITY HEADERS
# ============================================================


def test_security_headers_are_present(
    client,
):
    response = client.get(
        reverse(
            "health_live"
        )
    )

    assert (
        response[
            "Permissions-Policy"
        ]
    )

    assert (
        response[
            (
                "X-Permitted-"
                "Cross-Domain-Policies"
            )
        ]
        == "none"
    )

    assert (
        response[
            (
                "Cross-Origin-"
                "Resource-Policy"
            )
        ]
        == "same-origin"
    )


def test_csp_is_report_only_by_default(
    client,
):
    response = client.get(
        reverse(
            "health_live"
        )
    )

    assert (
        (
            "Content-Security-"
            "Policy-Report-Only"
        )
        in response
    )


@override_settings(
    PREDICTAI_CSP_REPORT_ONLY=False,
)
def test_csp_can_be_enforced(
    client,
):
    response = client.get(
        reverse(
            "health_live"
        )
    )

    assert (
        "Content-Security-Policy"
        in response
    )


# ============================================================
# REQUEST SIZE
# ============================================================


@override_settings(
    PREDICTAI_MAX_REQUEST_BYTES=32,
)
def test_large_request_is_rejected(
    client,
):
    response = client.post(
        reverse(
            "accounts:login"
        ),
        data={
            "email": (
                "a" * 100
            ),
            "password": (
                "b" * 100
            ),
        },
    )

    assert (
        response.status_code
        == 413
    )

    assert (
        "no-store"
        in response[
            "Cache-Control"
        ]
    )


# ============================================================
# RATE LIMITING
# ============================================================


@override_settings(
    PREDICTAI_RATE_LIMIT_ENABLED=True,
    PREDICTAI_RATE_LIMITS={
        "accounts:login": {
            "limit": 1,
            "window": 60,
        },
    },
)
def test_login_rate_limit(
    client,
    db,
):
    cache.clear()

    first = client.post(
        reverse(
            "accounts:login"
        ),
        data={
            "email": (
                "nobody@test.com"
            ),
            "password": (
                "invalid-password"
            ),
        },
    )

    second = client.post(
        reverse(
            "accounts:login"
        ),
        data={
            "email": (
                "nobody@test.com"
            ),
            "password": (
                "invalid-password"
            ),
        },
    )

    assert (
        first.status_code
        != 429
    )

    assert (
        second.status_code
        == 429
    )

    assert (
        second[
            "Retry-After"
        ]
        == "60"
    )

    cache.clear()


@override_settings(
    PREDICTAI_RATE_LIMIT_ENABLED=True,
    PREDICTAI_RATE_LIMITS={
        "accounts:login": {
            "limit": 2,
            "window": 60,
        },
    },
)
def test_rate_limit_headers(
    client,
    db,
):
    cache.clear()

    response = client.post(
        reverse(
            "accounts:login"
        ),
        data={
            "email": (
                "nobody@test.com"
            ),
            "password": (
                "invalid"
            ),
        },
    )

    assert (
        response[
            "X-RateLimit-Limit"
        ]
        == "2"
    )

    assert (
        response[
            "X-RateLimit-Remaining"
        ]
        == "1"
    )

    cache.clear()


# ============================================================
# CACHE
# ============================================================


def test_django_cache_is_operational():
    key = (
        "predictai-test-cache"
    )

    cache.set(
        key,
        "ok",
        timeout=30,
    )

    assert (
        cache.get(
            key
        )
        == "ok"
    )

    cache.delete(
        key
    )

    assert (
        cache.get(
            key
        )
        is None
    )


# ============================================================
# SETTINGS
# ============================================================


def test_security_cookie_configuration(
    settings,
):
    assert (
        settings
        .SESSION_COOKIE_HTTPONLY
        is True
    )

    assert (
        settings
        .SESSION_COOKIE_SAMESITE
        == "Lax"
    )

    assert (
        settings
        .CSRF_COOKIE_SAMESITE
        == "Lax"
    )


def test_clickjacking_protection(
    settings,
):
    assert (
        settings.X_FRAME_OPTIONS
        == "DENY"
    )


def test_content_type_sniffing_is_disabled(
    settings,
):
    assert (
        settings
        .SECURE_CONTENT_TYPE_NOSNIFF
        is True
    )


def test_request_limit_is_positive(
    settings,
):
    assert (
        settings
        .PREDICTAI_MAX_REQUEST_BYTES
        > 0
    )