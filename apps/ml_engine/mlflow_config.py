from __future__ import annotations

import os
from dataclasses import dataclass

import mlflow
from django.conf import settings as django_settings


# ============================================================
# VALEURS PAR DÉFAUT
# ============================================================


DEFAULT_MLFLOW_TRACKING_URI = (
    "http://127.0.0.1:5050"
)

DEFAULT_MLFLOW_EXPERIMENT_NAME = (
    "PredictAI-Churn"
)

DEFAULT_MLFLOW_REGISTERED_MODEL_NAME = (
    "PredictAI-Churn-Model"
)

DEFAULT_MLFLOW_REGISTERED_MODEL_ALIAS = (
    "champion"
)


# ============================================================
# CONFIGURATION
# ============================================================


@dataclass(
    frozen=True,
)
class MLflowSettings:
    tracking_uri: str
    experiment_name: str
    registered_model_name: str
    registered_model_alias: str
    model_uri: str


# ============================================================
# LECTURE CONFIGURATION
# ============================================================


def _get_config_value(
    *,
    django_name: str,
    environment_name: str,
    default: str,
) -> str:
    """
    Lit d'abord la configuration Django
    lorsqu'elle est disponible.

    Sinon, utilise directement la variable
    d'environnement.

    Cela permet à ce module de fonctionner :
    - dans Django ;
    - dans les scripts standalone.
    """

    if django_settings.configured:
        django_value = getattr(
            django_settings,
            django_name,
            None,
        )

        if (
            django_value is not None
            and str(
                django_value
            ).strip()
        ):
            return str(
                django_value
            ).strip()

    return str(
        os.getenv(
            environment_name,
            default,
        )
    ).strip()


# ============================================================
# SETTINGS MLFLOW
# ============================================================


def get_mlflow_settings() -> MLflowSettings:
    """
    Retourne la configuration MLflow
    actuellement active.
    """

    tracking_uri = (
        _get_config_value(
            django_name=(
                "MLFLOW_TRACKING_URI"
            ),
            environment_name=(
                "MLFLOW_TRACKING_URI"
            ),
            default=(
                DEFAULT_MLFLOW_TRACKING_URI
            ),
        )
    )

    experiment_name = (
        _get_config_value(
            django_name=(
                "MLFLOW_EXPERIMENT_NAME"
            ),
            environment_name=(
                "MLFLOW_EXPERIMENT_NAME"
            ),
            default=(
                DEFAULT_MLFLOW_EXPERIMENT_NAME
            ),
        )
    )

    registered_model_name = (
        _get_config_value(
            django_name=(
                "MLFLOW_REGISTERED_MODEL_NAME"
            ),
            environment_name=(
                "MLFLOW_REGISTERED_MODEL_NAME"
            ),
            default=(
                DEFAULT_MLFLOW_REGISTERED_MODEL_NAME
            ),
        )
    )

    registered_model_alias = (
        _get_config_value(
            django_name=(
                "MLFLOW_REGISTERED_MODEL_ALIAS"
            ),
            environment_name=(
                "MLFLOW_REGISTERED_MODEL_ALIAS"
            ),
            default=(
                DEFAULT_MLFLOW_REGISTERED_MODEL_ALIAS
            ),
        )
    )

    default_model_uri = (
        f"models:/"
        f"{registered_model_name}"
        f"@{registered_model_alias}"
    )

    model_uri = (
        _get_config_value(
            django_name=(
                "PREDICTAI_MLFLOW_MODEL_URI"
            ),
            environment_name=(
                "PREDICTAI_MLFLOW_MODEL_URI"
            ),
            default=(
                default_model_uri
            ),
        )
    )

    return MLflowSettings(
        tracking_uri=(
            tracking_uri
        ),
        experiment_name=(
            experiment_name
        ),
        registered_model_name=(
            registered_model_name
        ),
        registered_model_alias=(
            registered_model_alias
        ),
        model_uri=(
            model_uri
        ),
    )


# ============================================================
# CONFIGURATION TRACKING UNIQUEMENT
# ============================================================


def configure_mlflow_tracking() -> str:
    """
    Configure uniquement le Tracking URI.

    Cette fonction est utilisée pendant
    l'inférence.

    Elle ne crée ni expérience ni run.
    """

    settings = (
        get_mlflow_settings()
    )

    mlflow.set_tracking_uri(
        settings.tracking_uri
    )

    return (
        mlflow.get_tracking_uri()
    )


# ============================================================
# CONFIGURATION COMPLÈTE
# ============================================================


def configure_mlflow():
    """
    Configure MLflow puis sélectionne
    l'expérience PredictAI.

    Utilisé par les scripts de tracking
    et d'enregistrement.

    Aucun run n'est démarré ici.
    """

    settings = (
        get_mlflow_settings()
    )

    configure_mlflow_tracking()

    experiment = (
        mlflow.set_experiment(
            settings.experiment_name
        )
    )

    return {
        "tracking_uri": (
            mlflow.get_tracking_uri()
        ),
        "experiment_id": (
            experiment.experiment_id
        ),
        "experiment_name": (
            experiment.name
        ),
        "registered_model_name": (
            settings.registered_model_name
        ),
        "registered_model_alias": (
            settings.registered_model_alias
        ),
        "model_uri": (
            settings.model_uri
        ),
    }