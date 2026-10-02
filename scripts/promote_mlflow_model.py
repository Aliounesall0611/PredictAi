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
from mlflow.exceptions import (  # noqa: E402
    MlflowException,
)

from apps.ml_engine.mlflow_config import (  # noqa: E402
    configure_mlflow,
)
from apps.ml_engine.services import (  # noqa: E402
    predict_churn,
)


# ============================================================
# CONSTANTES
# ============================================================


DEFAULT_ALIAS = (
    "champion"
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
            "Promouvoir une version "
            "PredictAI validée vers "
            "un alias MLflow."
        )
    )

    parser.add_argument(
        "--version",
        required=True,
        help=(
            "Version du Model Registry "
            "à promouvoir."
        ),
    )

    parser.add_argument(
        "--alias",
        default=DEFAULT_ALIAS,
        help=(
            "Alias MLflow à attribuer. "
            "Défaut : champion."
        ),
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help=(
            "Autorise le déplacement "
            "d'un alias existant vers "
            "une autre version."
        ),
    )

    return parser.parse_args()


# ============================================================
# VALIDATION DE LA VERSION
# ============================================================


def validate_registry_version(
    model_version,
) -> None:
    """
    Refuse la promotion si les contrôles
    réalisés à la Phase 10.5 ne sont pas
    validés.
    """

    tags = (
        model_version.tags
        or {}
    )

    validation_status = (
        tags.get(
            "validation_status"
        )
    )

    django_parity = (
        tags.get(
            "django_parity"
        )
    )

    if (
        validation_status
        != "validated"
    ):
        raise RuntimeError(
            "Promotion refusée : "
            "validation_status doit "
            "être 'validated'. "
            f"Valeur actuelle : "
            f"{validation_status!r}"
        )

    if (
        django_parity
        != "passed"
    ):
        raise RuntimeError(
            "Promotion refusée : "
            "django_parity doit "
            "être 'passed'. "
            f"Valeur actuelle : "
            f"{django_parity!r}"
        )


# ============================================================
# RECHERCHE ALIAS EXISTANT
# ============================================================


def get_existing_alias_version(
    *,
    client: MlflowClient,
    model_name: str,
    alias: str,
):
    """
    Retourne la version actuellement
    pointée par l'alias.

    Retourne None si l'alias n'existe pas.
    """

    try:
        return (
            client
            .get_model_version_by_alias(
                name=model_name,
                alias=alias,
            )
        )

    except MlflowException as exc:
        message = str(
            exc
        ).lower()

        if (
            "not found"
            in message
            or "does not exist"
            in message
            or "alias"
            in message
            and "not"
            in message
        ):
            return None

        raise


# ============================================================
# PARITÉ
# ============================================================


def assert_same_prediction(
    *,
    django_result: dict,
    alias_result: dict,
) -> None:
    """
    Vérifie que le modèle appelé via
    l'alias produit la même sortie que
    le moteur Django actuel.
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

        alias_value = (
            alias_result[
                field
            ]
        )

        if (
            alias_value
            != django_value
        ):
            raise RuntimeError(
                "Incohérence Django / alias "
                f"pour '{field}'. "
                f"Django="
                f"{django_value!r}, "
                f"Alias="
                f"{alias_value!r}"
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

        alias_value = float(
            alias_result[
                field
            ]
        )

        if not math.isclose(
            alias_value,
            django_value,
            rel_tol=0.0,
            abs_tol=1e-10,
        ):
            raise RuntimeError(
                "Incohérence Django / alias "
                f"pour '{field}'. "
                f"Django="
                f"{django_value!r}, "
                f"Alias="
                f"{alias_value!r}"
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
        "PredictAI - Promotion "
        "MLflow par alias"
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

    target_version = str(
        args.version
    )

    alias = str(
        args.alias
    ).strip()

    if not alias:
        raise ValueError(
            "L'alias MLflow ne peut "
            "pas être vide."
        )

    print(
        "Tracking URI :",
        tracking_uri,
    )

    print(
        "Registered Model :",
        registered_model_name,
    )

    print(
        "Version cible :",
        target_version,
    )

    print(
        "Alias cible :",
        alias,
    )

    print()

    # ========================================================
    # CLIENT
    # ========================================================

    client = (
        MlflowClient()
    )

    # ========================================================
    # VERSION CIBLE
    # ========================================================

    print(
        "Vérification de la "
        "version cible..."
    )

    target_model_version = (
        client.get_model_version(
            name=(
                registered_model_name
            ),
            version=(
                target_version
            ),
        )
    )

    validate_registry_version(
        target_model_version
    )

    print(
        "[OK] validation_status = "
        "validated"
    )

    print(
        "[OK] django_parity = "
        "passed"
    )

    print()

    # ========================================================
    # ALIAS EXISTANT
    # ========================================================

    existing_alias_version = (
        get_existing_alias_version(
            client=client,
            model_name=(
                registered_model_name
            ),
            alias=alias,
        )
    )

    if (
        existing_alias_version
        is not None
    ):

        existing_version = str(
            existing_alias_version.version
        )

        print(
            "Alias existant détecté :",
            alias,
            "→ version",
            existing_version,
        )

        if (
            existing_version
            == target_version
        ):
            print(
                "[OK] L'alias pointe déjà "
                "vers la version demandée."
            )

        elif not args.force:
            raise RuntimeError(
                "Promotion refusée : "
                f"l'alias '{alias}' pointe "
                f"déjà vers la version "
                f"{existing_version}. "
                "Utilisez --force uniquement "
                "si vous souhaitez réellement "
                "déplacer cet alias."
            )

        else:
            print(
                "Mode --force : "
                "l'alias sera déplacé."
            )

    # ========================================================
    # PROMOTION
    # ========================================================

    if (
        existing_alias_version
        is None
        or str(
            existing_alias_version.version
        )
        != target_version
    ):

        client.set_registered_model_alias(
            name=(
                registered_model_name
            ),
            alias=(
                alias
            ),
            version=(
                target_version
            ),
        )

        print(
            "[OK] Alias créé / mis à jour."
        )

    print()

    # ========================================================
    # VÉRIFICATION ALIAS
    # ========================================================

    alias_version = (
        client
        .get_model_version_by_alias(
            name=(
                registered_model_name
            ),
            alias=(
                alias
            ),
        )
    )

    resolved_version = str(
        alias_version.version
    )

    if (
        resolved_version
        != target_version
    ):
        raise RuntimeError(
            "L'alias ne pointe pas "
            "vers la version attendue. "
            f"Attendu={target_version}, "
            f"Obtenu={resolved_version}"
        )

    print(
        "Alias résolu :",
        alias,
        "→ version",
        resolved_version,
    )

    print()

    # ========================================================
    # URI PAR ALIAS
    # ========================================================

    alias_model_uri = (
        f"models:/"
        f"{registered_model_name}"
        f"@{alias}"
    )

    print(
        "Model URI par alias :",
        alias_model_uri,
    )

    print()

    # ========================================================
    # CHARGEMENT PAR ALIAS
    # ========================================================

    print(
        "Chargement du modèle "
        "via l'alias..."
    )

    alias_model = (
        mlflow.pyfunc.load_model(
            alias_model_uri
        )
    )

    # ========================================================
    # RÉFÉRENCE DJANGO
    # ========================================================

    django_result = (
        predict_churn(
            VALID_CUSTOMER.copy()
        )
    )

    # ========================================================
    # PRÉDICTION VIA ALIAS
    # ========================================================

    alias_input = pd.DataFrame(
        [
            VALID_CUSTOMER
        ]
    )

    alias_predictions = (
        alias_model.predict(
            alias_input
        )
    )

    if not isinstance(
        alias_predictions,
        pd.DataFrame,
    ):
        raise RuntimeError(
            "Le modèle chargé via "
            "l'alias doit retourner "
            "un DataFrame."
        )

    if (
        len(
            alias_predictions
        )
        != 1
    ):
        raise RuntimeError(
            "Le contrôle via alias devait "
            "retourner une seule prédiction."
        )

    alias_result = (
        alias_predictions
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
        "Prédiction alias :",
        alias_result[
            "prediction_label"
        ],
    )

    print(
        "Probabilité alias :",
        alias_result[
            "churn_probability"
        ],
    )

    print()

    # ========================================================
    # PARITÉ
    # ========================================================

    assert_same_prediction(
        django_result=(
            django_result
        ),
        alias_result=(
            alias_result
        ),
    )

    print(
        "[OK] Parité Django / "
        "alias validée."
    )

    print(
        "[OK] Alias :",
        alias,
    )

    print(
        "[OK] Version servie :",
        resolved_version,
    )

    print()

    print(
        "=" * 70
    )

    print(
        "Phase 10.6 validée "
        "techniquement."
    )

    print(
        "=" * 70
    )


if __name__ == "__main__":
    main()