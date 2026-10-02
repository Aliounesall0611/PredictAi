import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="profile@test.com",
        password="StrongPass123!",
        first_name="Alioune",
        last_name="Test",
    )


@pytest.fixture
def other_user(db):
    return User.objects.create_user(
        email="other-profile@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def authenticated_client(
    client,
    user,
):
    client.force_login(
        user
    )

    return client


@pytest.mark.django_db
def test_profile_requires_login(
    client,
):
    response = client.get(
        reverse(
            "accounts:profile"
        )
    )

    assert response.status_code == 302


@pytest.mark.django_db
def test_profile_page_loads(
    authenticated_client,
    user,
):
    response = authenticated_client.get(
        reverse(
            "accounts:profile"
        )
    )

    assert response.status_code == 200

    assert (
        "accounts/profile.html"
        in [
            template.name
            for template
            in response.templates
        ]
    )

    content = response.content.decode(
        "utf-8"
    )

    assert user.email in content


@pytest.mark.django_db
def test_profile_can_be_updated(
    authenticated_client,
    user,
):
    response = authenticated_client.post(
        reverse(
            "accounts:profile"
        ),
        {
            "first_name": "Alioune",
            "last_name": "Sall",
            "email": "new-profile@test.com",
        },
    )

    assert response.status_code == 302

    user.refresh_from_db()

    assert (
        user.first_name
        == "Alioune"
    )

    assert (
        user.last_name
        == "Sall"
    )

    assert (
        user.email
        == "new-profile@test.com"
    )


@pytest.mark.django_db
def test_profile_rejects_duplicate_email(
    authenticated_client,
    user,
    other_user,
):
    response = authenticated_client.post(
        reverse(
            "accounts:profile"
        ),
        {
            "first_name": "Alioune",
            "last_name": "Sall",
            "email": other_user.email,
        },
    )

    assert response.status_code == 200

    user.refresh_from_db()

    assert (
        user.email
        == "profile@test.com"
    )

    assert (
        "Un autre compte utilise déjà"
        in response.content.decode(
            "utf-8"
        )
    )


@pytest.mark.django_db
def test_profile_statistics_only_use_current_user(
    authenticated_client,
    user,
    other_user,
):
    Prediction.objects.create(
        user=user,
        input_data={},
        prediction=0,
        prediction_label="No Churn",
        churn_probability=0.20,
        risk_level="low",
        threshold=0.45,
        model_name="Test",
        model_version="1.0",
    )

    Prediction.objects.create(
        user=other_user,
        input_data={},
        prediction=1,
        prediction_label="Churn",
        churn_probability=0.90,
        risk_level="high",
        threshold=0.45,
        model_name="Test",
        model_version="1.0",
    )

    PredictionBatch.objects.create(
        user=user,
        original_filename="mine.csv",
        status=(
            PredictionBatch.STATUS_COMPLETED
        ),
    )

    PredictionBatch.objects.create(
        user=other_user,
        original_filename="private.csv",
        status=(
            PredictionBatch.STATUS_COMPLETED
        ),
    )

    response = authenticated_client.get(
        reverse(
            "accounts:profile"
        )
    )

    assert (
        response.context[
            "total_predictions"
        ]
        == 1
    )

    assert (
        response.context[
            "total_batches"
        ]
        == 1
    )


@pytest.mark.django_db
def test_password_change_requires_post(
    authenticated_client,
):
    response = authenticated_client.get(
        reverse(
            "accounts:change_password"
        )
    )

    assert response.status_code == 405


@pytest.mark.django_db
def test_user_can_change_password(
    authenticated_client,
    user,
):
    response = authenticated_client.post(
        reverse(
            "accounts:change_password"
        ),
        {
            "old_password": (
                "StrongPass123!"
            ),
            "new_password1": (
                "NewStrongPass456!"
            ),
            "new_password2": (
                "NewStrongPass456!"
            ),
        },
    )

    assert response.status_code == 302

    user.refresh_from_db()

    assert user.check_password(
        "NewStrongPass456!"
    )

    # Le changement de mot de passe
    # ne doit pas déconnecter l'utilisateur.
    response = authenticated_client.get(
        reverse(
            "accounts:profile"
        )
    )

    assert response.status_code == 200


@pytest.mark.django_db
def test_wrong_old_password_is_rejected(
    authenticated_client,
    user,
):
    response = authenticated_client.post(
        reverse(
            "accounts:change_password"
        ),
        {
            "old_password": (
                "WrongPassword123!"
            ),
            "new_password1": (
                "NewStrongPass456!"
            ),
            "new_password2": (
                "NewStrongPass456!"
            ),
        },
    )

    assert response.status_code == 200

    user.refresh_from_db()

    assert user.check_password(
        "StrongPass123!"
    )

    assert not user.check_password(
        "NewStrongPass456!"
    )