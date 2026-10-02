from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = (
        "django.db.models.BigAutoField"
    )

    name = "apps.notifications"

    verbose_name = (
        "Notifications et journal d'activité"
    )

    def ready(self):
        """
        Charge les signaux uniquement une fois
        que toutes les applications Django sont
        enregistrées.
        """

        from . import signals  # noqa: F401