from django.contrib.auth.models import AbstractUser
from django.db import models

from .managers import UserManager


class User(AbstractUser):
    """
    Utilisateur personnalisé de PredictAI.

    L'adresse e-mail est utilisée comme identifiant
    principal à la place du username Django.
    """

    class Role(models.TextChoices):
        USER = "user", "Utilisateur"
        ANALYST = "analyst", "Analyste"
        ADMIN = "admin", "Administrateur"

    username = None

    email = models.EmailField(
        "adresse e-mail",
        unique=True,
    )

    role = models.CharField(
        "rôle",
        max_length=20,
        choices=Role.choices,
        default=Role.USER,
    )

    created_at = models.DateTimeField(
        "date de création",
        auto_now_add=True,
    )

    USERNAME_FIELD = "email"

    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["-created_at"]

    def __str__(self):
        return self.email
