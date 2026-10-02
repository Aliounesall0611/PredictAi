from __future__ import annotations

import math
import os
import sys
from importlib.metadata import (
    PackageNotFoundError,
    version,
)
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

from django.conf import settings  # noqa: E402
from mlflow.models import (  # noqa: E402
    infer_signature,
)

from apps.ml_engine.mlflow_config import (  # noqa: E402
    configure_mlflow,
)
from apps.ml_engine.mlflow_model import (  # noqa: E402
    PredictAIChurnPyFuncModel,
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
# DÉPENDANCES DU MODÈLE
# ============================================================


MODEL_DEPENDENCIES = [
    "mlflow",
    "cloudpickle",
    "pandas",
    "numpy",
    "scikit-learn",
    "xgboost",
    "joblib",
]


def get_package_requirement(
    package_name: str,
) -> str:
    """
    Retourne :

        package==version

    à partir de l'environnement courant.
    """

    try:
        installed_version = version(
            package_name
        )

    except PackageNotFoundError as exc:
        raise RuntimeError(
            "Dépendance requise absente : "
            f"{package_name}"
        ) from exc

    return (
        f"{package_name}"
        f"=={installed_version}"
    )


def build_pip_requirements() -> list[str]:
    """
    Construit un environnement minimal
    reproductible pour le modèle MLflow.
    """

    return [
        get_package_requirement(
            package_name
        )
        for package_name
        in MODEL_DEPENDENCIES
    ]


# ============================================================
# OUTPUT EXAMPLE
# ============================================================


def build_output_example(
    prediction_result: dict,
) -> pd.DataFrame:
    """
    Construit l'exemple de sortie MLflow
    à partir du résultat officiel
    de predict_churn().
    """

    return pd.DataFrame(
        [
            {
                "prediction": int(
                    prediction_result[
                        "prediction"
                    ]
                ),
                "prediction_label": str(
                    prediction_result[
                        "prediction_label"
                    ]
                ),
                "churn_probability": float(
                    prediction_result[
                        "churn_probability"
                    ]
                ),
                "churn_probability_percent": (
                    float(
                        prediction_result[
                            "churn_probability_percent"
                        ]
                    )
                ),
                "threshold": float(
                    prediction_result[
                        "threshold"
                    ]
                ),
                "model_name": str(
                    prediction_result[
                        "model_name"
                    ]
                ),
                "model_version": str(
                    prediction_result[
                        "model_version"
                    ]
                ),
            }
        ]
    )


# ============================================================
# COMPARAISON
# ============================================================


def assert_same_prediction(
    *,
    django_result: dict,
    mlflow_result: dict,
) -> None:
    """
    Vérifie la parité stricte entre
    le moteur Django et MLflow.
    """

    exact_fields = (
        "prediction",
        "prediction_label",
        "model_name",
        "model_version",
    )

    for field in exact_fields:

        if (
            mlflow_result[
                field
            ]
            != django_result[
                field
            ]
        ):
            raise RuntimeError(
                "Incohérence MLflow/Django "
                f"pour '{field}'. "
                f"Django="
                f"{django_result[field]!r}, "
                f"MLflow="
                f"{mlflow_result[field]!r}"
            )

    float_fields = (
        "churn_probability",
        "churn_probability_percent",
        "threshold",
    )

    for field in float_fields:

        if not math.isclose(
            float(
                mlflow_result[
                    field
                ]
            ),
            float(
                django_result[
                    field
                ]
            ),
            rel_tol=0.0,
            abs_tol=1e-10,
        ):
            raise RuntimeError(
                "Incohérence MLflow/Django "
                f"pour '{field}'. "
                f"Django="
                f"{django_result[field]!r}, "
                f"MLflow="
                f"{mlflow_result[field]!r}"
            )


# ============================================================
# SCRIPT
# ============================================================


def main() -> None:
    print(
        "=" * 70
    )

    print(
        "PredictAI - Modèle MLflow "
        "avec signature"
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
    # ARTEFACT DU MODÈLE
    # ========================================================

    model_bundle_path = Path(
        settings.PREDICTAI_MODEL_PATH
    )

    if not model_bundle_path.exists():
        raise FileNotFoundError(
            "Le modèle PredictAI est "
            "introuvable : "
            f"{model_bundle_path}"
        )

    # ========================================================
    # BUNDLE
    # ========================================================

    bundle = (
        load_model_bundle()
    )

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

    # ========================================================
    # RÉSULTAT DE RÉFÉRENCE DJANGO
    # ========================================================

    django_result = (
        predict_churn(
            VALID_CUSTOMER.copy()
        )
    )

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

    # ========================================================
    # INPUT EXAMPLE
    # ========================================================

    input_example = pd.DataFrame(
        [
            VALID_CUSTOMER
        ]
    )

    # ========================================================
    # OUTPUT EXAMPLE
    # ========================================================

    output_example = (
        build_output_example(
            django_result
        )
    )

    # ========================================================
    # SIGNATURE
    # ========================================================

    signature = infer_signature(
        input_example,
        output_example,
    )

    print(
        "Signature MLflow créée."
    )

    print(
        "Colonnes d'entrée :",
        len(
            input_example.columns
        ),
    )

    print(
        "Colonnes de sortie :",
        len(
            output_example.columns
        ),
    )

    print()

    # ========================================================
    # DÉPENDANCES
    # ========================================================

    pip_requirements = (
        build_pip_requirements()
    )

    print(
        "Dépendances du modèle :"
    )

    for requirement in (
        pip_requirements
    ):
        print(
            " -",
            requirement,
        )

    print()

    # ========================================================
    # RUN
    # ========================================================

    run_name = (
        f"predictai-model-v"
        f"{model_version}-pyfunc-signed"
    )

    with mlflow.start_run(
        run_name=run_name,
        tags={
            "project": (
                "PredictAI"
            ),
            "task": (
                "customer_churn"
            ),
            "model_version": (
                model_version
            ),
            "model_format": (
                "mlflow-pyfunc"
            ),
            "signature_status": (
                "defined"
            ),
            "dependencies_status": (
                "explicit"
            ),
            "registry_status": (
                "not_registered"
            ),
        },
    ) as run:

        # ----------------------------------------------------
        # PARAMÈTRES
        # ----------------------------------------------------

        mlflow.log_params(
            {
                "model_name": (
                    model_name
                ),
                "model_version": (
                    model_version
                ),
                "decision_threshold": (
                    threshold
                ),
                "raw_input_feature_count": 19,
                "business_feature_count": 22,
                "output_column_count": 7,
                "task": (
                    "customer_churn_"
                    "binary_classification"
                ),
                "serving_interface": (
                    "mlflow.pyfunc"
                ),
            }
        )

        # ----------------------------------------------------
        # MODÈLE
        # ----------------------------------------------------

        model_info = (
            mlflow.pyfunc.log_model(
                name=(
                    "predictai_churn_pyfunc"
                ),
                python_model=(
                    PredictAIChurnPyFuncModel()
                ),
                artifacts={
                    "model_bundle": str(
                        model_bundle_path
                    ),
                },
                signature=(
                    signature
                ),
                input_example=(
                    input_example
                ),
                pip_requirements=(
                    pip_requirements
                ),
                infer_code_paths=True,
                metadata={
                    "project": (
                        "PredictAI"
                    ),
                    "model_name": (
                        model_name
                    ),
                    "model_version": (
                        model_version
                    ),
                    "input_feature_count": 19,
                    "business_feature_count": 22,
                    "output_column_count": 7,
                    "decision_threshold": (
                        threshold
                    ),
                    "signature_version": 1,
                },
            )
        )

        run_id = (
            run.info.run_id
        )

        model_uri = (
            model_info.model_uri
        )

    # ========================================================
    # RECHARGEMENT
    # ========================================================

    print(
        "Modèle MLflow signé enregistré."
    )

    print(
        "Run ID :",
        run_id,
    )

    print(
        "Model URI :",
        model_uri,
    )

    print()

    print(
        "Rechargement du modèle "
        "depuis MLflow..."
    )

    loaded_model = (
        mlflow.pyfunc.load_model(
            model_uri
        )
    )

    # ========================================================
    # PRÉDICTION MLFLOW
    # ========================================================

    mlflow_predictions = (
        loaded_model.predict(
            input_example
        )
    )

    if not isinstance(
        mlflow_predictions,
        pd.DataFrame,
    ):
        raise RuntimeError(
            "Le modèle MLflow doit "
            "retourner un DataFrame."
        )

    if len(
        mlflow_predictions
    ) != 1:
        raise RuntimeError(
            "Le test devait retourner "
            "une seule prédiction."
        )

    mlflow_result = (
        mlflow_predictions
        .iloc[0]
        .to_dict()
    )

    print(
        "Prédiction MLflow :",
        mlflow_result[
            "prediction_label"
        ],
    )

    print(
        "Probabilité MLflow :",
        mlflow_result[
            "churn_probability"
        ],
    )

    print()

    # ========================================================
    # PARITÉ DJANGO ↔ MLFLOW
    # ========================================================

    assert_same_prediction(
        django_result=(
            django_result
        ),
        mlflow_result=(
            mlflow_result
        ),
    )

    print(
        "[OK] Parité Django / MLflow."
    )

    print(
        "[OK] Signature MLflow enregistrée."
    )

    print(
        "[OK] Exemple d'entrée enregistré."
    )

    print(
        "[OK] Dépendances explicites enregistrées."
    )

    print()

    print(
        "=" * 70
    )

    print(
        "Phase 10.4 validée techniquement."
    )

    print(
        "=" * 70
    )


if __name__ == "__main__":
    main()