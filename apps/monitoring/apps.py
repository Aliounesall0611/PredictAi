from django.apps import AppConfig


class MonitoringConfig(AppConfig):
    """
    Configuration de l'application Monitoring.

    Aucun accès à PostgreSQL ne doit avoir lieu
    dans ready().

    Les métriques métier sont collectées
    uniquement lorsqu'un client appelle
    /metrics/.
    """

    default_auto_field = (
        "django.db.models.BigAutoField"
    )

    name = "apps.monitoring"

    verbose_name = (
        "Monitoring PredictAI"
    )