from __future__ import annotations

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
# IMPORT
# ============================================================


from apps.ml_engine.mlflow_config import (  # noqa: E402
    configure_mlflow,
)


# ============================================================
# SCRIPT
# ============================================================


def main():
    print(
        "=" * 70
    )

    print(
        "PredictAI - Vérification MLflow"
    )

    print(
        "=" * 70
    )

    print()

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

    print(
        "Experiment ID :",
        configuration[
            "experiment_id"
        ],
    )

    print(
        "Nom du modèle enregistré :",
        configuration[
            "registered_model_name"
        ],
    )

    print()

    print(
        "Connexion MLflow réussie."
    )


if __name__ == "__main__":
    main()