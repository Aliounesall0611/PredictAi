from __future__ import annotations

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
#
# Ce script utilise load_model_bundle(),
# qui dépend de django.conf.settings.
#
# Comme ce fichier est exécuté directement
# avec :
#
#     python scripts/log_current_model_mlflow.py
#
# Django doit être configuré manuellement
# avant l'import du moteur ML.
# ============================================================


os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings",
)


import django  # noqa: E402


django.setup()


# ============================================================
# IMPORTS APRÈS INITIALISATION DJANGO
# ============================================================


import mlflow  # noqa: E402

from apps.ml_engine.mlflow_config import (  # noqa: E402
    configure_mlflow,
)

from apps.ml_engine.services import (  # noqa: E402
    load_model_bundle,
)


# ============================================================
# CHEMINS
# ============================================================


MODEL_ARTIFACT_PATH = (
    PROJECT_ROOT
    / "artifacts"
    / "models"
    / "predictai_churn_v1.joblib"
)


GLOBAL_SHAP_CSV_PATH = (
    PROJECT_ROOT
    / "artifacts"
    / "explainability"
    / "global_shap_business_importance.csv"
)


GLOBAL_SHAP_JSON_PATH = (
    PROJECT_ROOT
    / "artifacts"
    / "explainability"
    / "global_shap_business_explanation.json"
)


# ============================================================
# HELPERS
# ============================================================


def get_estimator_metadata(
    pipeline,
) -> dict:
    """
    Récupère quelques informations utiles
    sur le pipeline et le modèle final.
    """

    metadata = {
        "pipeline_class": (
            pipeline.__class__.__name__
        ),
    }

    named_steps = getattr(
        pipeline,
        "named_steps",
        {},
    )

    preprocessor = named_steps.get(
        "preprocessor"
    )

    estimator = named_steps.get(
        "model"
    )

    # --------------------------------------------------------
    # PREPROCESSOR
    # --------------------------------------------------------

    if preprocessor is not None:
        metadata[
            "preprocessor_class"
        ] = (
            preprocessor
            .__class__
            .__name__
        )

        try:
            transformed_features = (
                preprocessor
                .get_feature_names_out()
            )

            metadata[
                "technical_feature_count"
            ] = len(
                transformed_features
            )

        except Exception:
            metadata[
                "technical_feature_count"
            ] = "unknown"

    # --------------------------------------------------------
    # ESTIMATEUR
    # --------------------------------------------------------

    if estimator is not None:
        metadata[
            "estimator_class"
        ] = (
            estimator
            .__class__
            .__name__
        )

        params = (
            estimator.get_params()
            if hasattr(
                estimator,
                "get_params",
            )
            else {}
        )

        # ----------------------------------------------------
        # PARAMÈTRES XGBOOST PRINCIPAUX
        # ----------------------------------------------------

        selected_params = (
            "n_estimators",
            "max_depth",
            "learning_rate",
            "subsample",
            "colsample_bytree",
            "min_child_weight",
            "gamma",
            "reg_alpha",
            "reg_lambda",
            "random_state",
        )

        for parameter_name in selected_params:

            if parameter_name in params:
                metadata[
                    f"model_{parameter_name}"
                ] = params[
                    parameter_name
                ]

    return metadata


def log_existing_artifact(
    path: Path,
    *,
    artifact_path: str,
) -> None:
    """
    Enregistre un artefact uniquement
    s'il existe réellement.
    """

    if not path.exists():
        print(
            f"[IGNORÉ] Artefact absent : "
            f"{path}"
        )

        return

    mlflow.log_artifact(
        str(path),
        artifact_path=artifact_path,
    )

    print(
        f"[OK] Artefact enregistré : "
        f"{path.name}"
    )


# ============================================================
# SCRIPT
# ============================================================


def main():
    print(
        "=" * 70
    )

    print(
        "PredictAI - Enregistrement "
        "du modèle actuel dans MLflow"
    )

    print(
        "=" * 70
    )

    print()

    # ========================================================
    # CONFIGURATION MLFLOW
    # ========================================================

    configuration = (
        configure_mlflow()
    )

    print(
        "Tracking URI :",
        configuration[
            "tracking_uri"
        ],
    )

    print(
        "Expérience :",
        configuration[
            "experiment_name"
        ],
    )

    print()

    # ========================================================
    # VÉRIFICATION ARTEFACT MODÈLE
    # ========================================================

    if not MODEL_ARTIFACT_PATH.exists():
        raise FileNotFoundError(
            "Artefact du modèle introuvable : "
            f"{MODEL_ARTIFACT_PATH}"
        )

    # ========================================================
    # CHARGEMENT DU BUNDLE
    # ========================================================

    bundle = (
        load_model_bundle()
    )

    pipeline = bundle[
        "model"
    ]

    model_name = str(
        bundle[
            "model_name"
        ]
    )

    model_version = str(
        bundle[
            "version"
        ]
    )

    threshold = float(
        bundle[
            "threshold"
        ]
    )

    # ========================================================
    # MÉTADONNÉES TECHNIQUES
    # ========================================================

    estimator_metadata = (
        get_estimator_metadata(
            pipeline
        )
    )

    # ========================================================
    # PARAMÈTRES DU RUN
    # ========================================================

    run_params = {
        "model_name": (
            model_name
        ),
        "model_version": (
            model_version
        ),
        "decision_threshold": (
            threshold
        ),
        "task": (
            "customer_churn_binary_classification"
        ),
        "raw_input_feature_count": 19,
        "business_feature_count": 22,
        **estimator_metadata,
    }

    # ========================================================
    # TAGS
    # ========================================================

    run_tags = {
        "project": (
            "PredictAI"
        ),
        "application": (
            "predictai"
        ),
        "task": (
            "customer_churn"
        ),
        "model_status": (
            "current_application_model"
        ),
        "source": (
            "existing_production_artifact"
        ),
        "model_version": (
            model_version
        ),
        "explainability": (
            "SHAP"
        ),
    }

    # ========================================================
    # RUN MLFLOW
    # ========================================================

    run_name = (
        f"predictai-model-v"
        f"{model_version}-baseline"
    )

    with mlflow.start_run(
        run_name=run_name,
        tags=run_tags,
    ) as run:

        # ----------------------------------------------------
        # PARAMÈTRES
        # ----------------------------------------------------

        mlflow.log_params(
            run_params
        )

        # ----------------------------------------------------
        # ARTEFACT EXACT UTILISÉ PAR DJANGO
        # ----------------------------------------------------

        log_existing_artifact(
            MODEL_ARTIFACT_PATH,
            artifact_path=(
                "production_model"
            ),
        )

        # ----------------------------------------------------
        # ARTEFACTS SHAP GLOBAUX
        # ----------------------------------------------------

        log_existing_artifact(
            GLOBAL_SHAP_CSV_PATH,
            artifact_path=(
                "explainability"
            ),
        )

        log_existing_artifact(
            GLOBAL_SHAP_JSON_PATH,
            artifact_path=(
                "explainability"
            ),
        )

        # ----------------------------------------------------
        # NOTES DU RUN
        # ----------------------------------------------------

        mlflow.set_tag(
            "mlflow.note.content",
            (
                "Premier run MLflow de PredictAI. "
                "Il référence le modèle actuellement "
                "utilisé par l'application Django. "
                "Aucun réentraînement n'a été effectué "
                "pendant ce run. Les métriques de "
                "performance seront ajoutées dans une "
                "étape dédiée après validation de la "
                "provenance du jeu d'évaluation."
            ),
        )

        # ----------------------------------------------------
        # SORTIE
        # ----------------------------------------------------

        print()

        print(
            "Run MLflow créé avec succès."
        )

        print(
            "Run ID :",
            run.info.run_id,
        )

        print(
            "Nom du run :",
            run_name,
        )

        print(
            "Modèle :",
            model_name,
        )

        print(
            "Version :",
            model_version,
        )

        print(
            "Seuil :",
            threshold,
        )

        print()

        print(
            "Artefact principal :"
        )

        print(
            MODEL_ARTIFACT_PATH
        )

        print()

        print(
            "Aucune métrique de performance "
            "n'a été enregistrée à cette étape."
        )

    print()

    print(
        "=" * 70
    )

    print(
        "Enregistrement terminé."
    )

    print(
        "=" * 70
    )


if __name__ == "__main__":
    main()