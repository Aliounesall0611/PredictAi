from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path


# ============================================================
# RACINE DU PROJET
# ============================================================


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(
        0,
        str(PROJECT_ROOT),
    )


# ============================================================
# INITIALISATION DJANGO
# ============================================================


os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings",
)


import django  # noqa: E402


django.setup()


# ============================================================
# IMPORTS
# ============================================================


import mlflow  # noqa: E402
import pandas as pd  # noqa: E402

from mlflow import MlflowClient  # noqa: E402

from apps.ml_engine.mlflow_config import (  # noqa: E402
    configure_mlflow,
)
from apps.ml_engine.services import (  # noqa: E402
    load_model_bundle,
    predict_churn,
)


# ============================================================
# CLIENT DE VALIDATION
# ============================================================


VALID_CUSTOMER = {
    "gender": "Female",
    "SeniorCitizen": "No",
    "Partner": "Yes",
    "Dependents": "No",
    "tenure": 12,
    "PhoneService": "Yes",
    "MultipleLines": "No",
    "InternetService": "Fiber optic",
    "OnlineSecurity": "No",
    "OnlineBackup": "Yes",
    "DeviceProtection": "No",
    "TechSupport": "No",
    "StreamingTV": "Yes",
    "StreamingMovies": "Yes",
    "Contract": "Month-to-month",
    "PaperlessBilling": "Yes",
    "PaymentMethod": "Electronic check",
    "MonthlyCharges": 89.50,
    "TotalCharges": 1074.00,
}


# ============================================================
# ARGUMENTS
# ============================================================


def parse_arguments():
    parser = argparse.ArgumentParser(
        description=(
            "Enregistre un Logged Model "
            "PredictAI dans le MLflow "
            "Model Registry."
        )
    )

    parser.add_argument(
        "--model-uri",
        required=True,
        help=(
            "URI du Logged Model MLflow, "
            "par exemple models:/m-xxxx."
        ),
    )

    return parser.parse_args()


# ============================================================
# PARITÉ
# ============================================================


def assert_registry_prediction_matches_django(
    *,
    django_result: dict,
    registry_result: dict,
) -> None:
    """
    Vérifie que le modèle chargé depuis
    le Registry donne la même sortie
    que le moteur Django actuel.
    """

    exact_fields = (
        "prediction",
        "prediction_label",
        "model_name",
        "model_version",
    )

    for field in exact_fields:

        django_value = (
            django_result[
                field
            ]
        )

        registry_value = (
            registry_result[
                field
            ]
        )

        if (
            registry_value
            != django_value
        ):
            raise RuntimeError(
                "Incohérence entre Django "
                "et le Model Registry pour "
                f"'{field}'. "
                f"Django="
                f"{django_value!r}, "
                f"Registry="
                f"{registry_value!r}"
            )

    float_fields = (
        "churn_probability",
        "churn_probability_percent",
        "threshold",
    )

    for field in float_fields:

        django_value = float(
            django_result[
                field
            ]
        )

        registry_value = float(
            registry_result[
                field
            ]
        )

        if not math.isclose(
            registry_value,
            django_value,
            rel_tol=0.0,
            abs_tol=1e-10,
        ):
            raise RuntimeError(
                "Incohérence entre Django "
                "et le Model Registry pour "
                f"'{field}'. "
                f"Django="
                f"{django_value!r}, "
                f"Registry="
                f"{registry_value!r}"
            )


# ============================================================
# DESCRIPTION DU MODÈLE
# ============================================================


def build_registered_model_description() -> str:
    return (
        "Modèle de classification du churn client "
        "utilisé par PredictAI. "
        "Le modèle reçoit 19 variables client brutes, "
        "applique le feature engineering PredictAI, "
        "puis le pipeline XGBoost et le seuil métier "
        "configuré dans le bundle. "
        "Les versions enregistrées dans ce Registry "
        "doivent avoir passé les tests de parité "
        "Django / MLflow avant promotion."
    )


# ============================================================
# DESCRIPTION DE VERSION
# ============================================================


def build_version_description(
    *,
    application_version: str,
    model_name: str,
    threshold: float,
) -> str:
    return (
        "Version MLflow du modèle PredictAI "
        f"{model_name}, version applicative "
        f"{application_version}, "
        f"seuil de décision {threshold:.6f}. "
        "Modèle PyFunc signé et validé "
        "contre predict_churn()."
    )


# ============================================================
# SCRIPT
# ============================================================


def main() -> None:
    args = parse_arguments()

    print(
        "=" * 70
    )

    print(
        "PredictAI - MLflow Model Registry"
    )

    print(
        "=" * 70
    )

    print()

    # ========================================================
    # CONFIGURATION
    # ========================================================

    configuration = (
        configure_mlflow()
    )

    tracking_uri = (
        configuration[
            "tracking_uri"
        ]
    )

    registered_model_name = (
        configuration[
            "registered_model_name"
        ]
    )

    source_model_uri = (
        args.model_uri
    )

    print(
        "Tracking URI :",
        tracking_uri,
    )

    print(
        "Modèle enregistré :",
        registered_model_name,
    )

    print(
        "Source Model URI :",
        source_model_uri,
    )

    print()

    # ========================================================
    # BUNDLE ACTUEL
    # ========================================================

    bundle = (
        load_model_bundle()
    )

    application_model_name = str(
        bundle[
            "model_name"
        ]
    )

    application_model_version = str(
        bundle[
            "version"
        ]
    )

    threshold = float(
        bundle[
            "threshold"
        ]
    )

    print(
        "Modèle applicatif :",
        application_model_name,
    )

    print(
        "Version applicative :",
        application_model_version,
    )

    print(
        "Seuil :",
        threshold,
    )

    print()

    # ========================================================
    # CLIENT MLFLOW
    # ========================================================

    client = MlflowClient()

    # ========================================================
    # ENREGISTREMENT DANS LE REGISTRY
    # ========================================================

    print(
        "Création de la version "
        "dans le Model Registry..."
    )

    model_version = (
        mlflow.register_model(
            model_uri=(
                source_model_uri
            ),
            name=(
                registered_model_name
            ),
            await_registration_for=300,
            tags={
                "project": (
                    "PredictAI"
                ),
                "task": (
                    "customer_churn"
                ),
                "application_model_name": (
                    application_model_name
                ),
                "application_model_version": (
                    application_model_version
                ),
                "decision_threshold": (
                    str(
                        threshold
                    )
                ),
                "signature_status": (
                    "validated"
                ),
                "django_parity": (
                    "pending_registry_check"
                ),
            },
        )
    )

    registry_version = str(
        model_version.version
    )

    print(
        "Version Registry créée :",
        registry_version,
    )

    print()

    # ========================================================
    # MÉTADONNÉES DU REGISTERED MODEL
    # ========================================================

    client.update_registered_model(
        name=(
            registered_model_name
        ),
        description=(
            build_registered_model_description()
        ),
    )

    client.set_registered_model_tag(
        name=(
            registered_model_name
        ),
        key=(
            "project"
        ),
        value=(
            "PredictAI"
        ),
    )

    client.set_registered_model_tag(
        name=(
            registered_model_name
        ),
        key=(
            "task"
        ),
        value=(
            "customer_churn"
        ),
    )

    client.set_registered_model_tag(
        name=(
            registered_model_name
        ),
        key=(
            "framework"
        ),
        value=(
            "mlflow.pyfunc"
        ),
    )

    # ========================================================
    # MÉTADONNÉES DE LA VERSION
    # ========================================================

    client.update_model_version(
        name=(
            registered_model_name
        ),
        version=(
            registry_version
        ),
        description=(
            build_version_description(
                application_version=(
                    application_model_version
                ),
                model_name=(
                    application_model_name
                ),
                threshold=(
                    threshold
                ),
            )
        ),
    )

    client.set_model_version_tag(
        name=(
            registered_model_name
        ),
        version=(
            registry_version
        ),
        key=(
            "validation_status"
        ),
        value=(
            "parity_pending"
        ),
    )

    # ========================================================
    # URI DU REGISTRY
    # ========================================================

    registry_model_uri = (
        f"models:/"
        f"{registered_model_name}/"
        f"{registry_version}"
    )

    print(
        "Registry URI :",
        registry_model_uri,
    )

    print()

    # ========================================================
    # CHARGEMENT DEPUIS LE REGISTRY
    # ========================================================

    print(
        "Chargement du modèle "
        "depuis le Registry..."
    )

    registry_model = (
        mlflow.pyfunc.load_model(
            registry_model_uri
        )
    )

    # ========================================================
    # PRÉDICTION DJANGO
    # ========================================================

    django_result = (
        predict_churn(
            VALID_CUSTOMER.copy()
        )
    )

    # ========================================================
    # PRÉDICTION REGISTRY
    # ========================================================

    registry_input = pd.DataFrame(
        [
            VALID_CUSTOMER
        ]
    )

    registry_predictions = (
        registry_model.predict(
            registry_input
        )
    )

    if not isinstance(
        registry_predictions,
        pd.DataFrame,
    ):
        raise RuntimeError(
            "Le modèle chargé depuis "
            "le Registry doit retourner "
            "un DataFrame pandas."
        )

    if (
        len(
            registry_predictions
        )
        != 1
    ):
        raise RuntimeError(
            "Le contrôle Registry devait "
            "produire une seule prédiction."
        )

    registry_result = (
        registry_predictions
        .iloc[0]
        .to_dict()
    )

    # ========================================================
    # AFFICHAGE
    # ========================================================

    print(
        "Prédiction Django :",
        django_result[
            "prediction_label"
        ],
    )

    print(
        "Probabilité Django :",
        django_result[
            "churn_probability"
        ],
    )

    print()

    print(
        "Prédiction Registry :",
        registry_result[
            "prediction_label"
        ],
    )

    print(
        "Probabilité Registry :",
        registry_result[
            "churn_probability"
        ],
    )

    print()

    # ========================================================
    # VALIDATION DE PARITÉ
    # ========================================================

    assert_registry_prediction_matches_django(
        django_result=(
            django_result
        ),
        registry_result=(
            registry_result
        ),
    )

    # ========================================================
    # TAG FINAL DE VALIDATION
    # ========================================================

    client.set_model_version_tag(
        name=(
            registered_model_name
        ),
        version=(
            registry_version
        ),
        key=(
            "validation_status"
        ),
        value=(
            "validated"
        ),
    )

    client.set_model_version_tag(
        name=(
            registered_model_name
        ),
        version=(
            registry_version
        ),
        key=(
            "django_parity"
        ),
        value=(
            "passed"
        ),
    )

    client.set_model_version_tag(
        name=(
            registered_model_name
        ),
        version=(
            registry_version
        ),
        key=(
            "application_model_version"
        ),
        value=(
            application_model_version
        ),
    )

    # ========================================================
    # VÉRIFICATION FINALE
    # ========================================================

    final_version = (
        client.get_model_version(
            name=(
                registered_model_name
            ),
            version=(
                registry_version
            ),
        )
    )

    print(
        "[OK] Modèle enregistré "
        "dans le Registry."
    )

    print(
        "[OK] Chargement depuis "
        "le Registry réussi."
    )

    print(
        "[OK] Parité Django / "
        "Registry validée."
    )

    print()

    print(
        "Nom Registry :",
        final_version.name,
    )

    print(
        "Version Registry :",
        final_version.version,
    )

    print(
        "Application version :",
        application_model_version,
    )

    print(
        "Validation :",
        final_version.tags.get(
            "validation_status"
        ),
    )

    print()

    print(
        "Aucun alias de production "
        "n'a encore été créé."
    )

    print()

    print(
        "=" * 70
    )

    print(
        "Phase 10.5 validée techniquement."
    )

    print(
        "=" * 70
    )


if __name__ == "__main__":
    main()