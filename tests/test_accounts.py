import pytest
from django.contrib.auth import get_user_model


@pytest.mark.django_db
def test_create_user_with_email():
    """
    Un utilisateur standard doit pouvoir être créé
    avec une adresse e-mail et un mot de passe.
    """

    User = get_user_model()

    user = User.objects.create_user(
        email="client@example.com",
        password="StrongPassword123!",
    )

    assert user.email == "client@example.com"
    assert user.role == User.Role.USER
    assert user.is_active is True
    assert user.is_staff is False
    assert user.is_superuser is False

    assert user.check_password(
        "StrongPassword123!"
    )


@pytest.mark.django_db
def test_user_email_is_required():
    """
    La création d'un utilisateur sans e-mail
    doit être refusée.
    """

    User = get_user_model()

    with pytest.raises(
        ValueError,
        match="Une adresse e-mail est obligatoire",
    ):
        User.objects.create_user(
            email="",
            password="StrongPassword123!",
        )


@pytest.mark.django_db
def test_create_superuser():
    """
    Un superutilisateur doit disposer des
    permissions administratives.
    """

    User = get_user_model()

    user = User.objects.create_superuser(
        email="admin@example.com",
        password="StrongPassword123!",
    )

    assert user.role == User.Role.ADMIN
    assert user.is_staff is True
    assert user.is_superuser is True