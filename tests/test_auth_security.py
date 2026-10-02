import pytest
from django.urls import reverse

from apps.accounts.models import User


@pytest.fixture
def security_user(db):
    return User.objects.create_user(
        email="security@test.com",
        password="StrongPass123!",
    )


@pytest.mark.django_db
def test_logout_requires_post(
    client,
    security_user,
):
    client.force_login(
        security_user
    )

    response = client.get(
        reverse(
            "accounts:logout"
        )
    )

    assert response.status_code == 405


@pytest.mark.django_db
def test_logout_ends_session(
    client,
    security_user,
):
    client.force_login(
        security_user
    )

    response = client.post(
        reverse(
            "accounts:logout"
        )
    )

    assert response.status_code == 302

    assert response.url == reverse(
        "accounts:login"
    )

    response = client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    assert response.status_code == 302

    assert (
        reverse(
            "accounts:login"
        )
        in response.url
    )


@pytest.mark.django_db
def test_private_dashboard_is_not_cached(
    client,
    security_user,
):
    client.force_login(
        security_user
    )

    response = client.get(
        reverse(
            "dashboard:dashboard"
        )
    )

    assert response.status_code == 200

    cache_control = response.headers.get(
        "Cache-Control",
        "",
    )

    assert "no-store" in cache_control

    assert "no-cache" in cache_control


@pytest.mark.django_db
def test_private_prediction_page_is_not_cached(
    client,
    security_user,
):
    client.force_login(
        security_user
    )

    response = client.get(
        reverse(
            "predictions:predict"
        )
    )

    assert response.status_code == 200

    cache_control = response.headers.get(
        "Cache-Control",
        "",
    )

    assert "no-store" in cache_control