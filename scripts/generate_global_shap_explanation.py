from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import django
import pandas as pd


# ============================================================
# INITIALISATION DJANGO
# ============================================================


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)

if (
    str(PROJECT_ROOT)
    not in sys.path
):
    sys.path.insert(
        0,
        str(PROJECT_ROOT),
    )

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings",
)

django.setup()


from apps.ml_engine.global_explainability import (  # noqa: E402
    explain_global_churn,
)


# ============================================================
# CHEMINS
# ============================================================


DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "telco_churn_clean.csv"
)

OUTPUT_DIRECTORY = (
    PROJECT_ROOT
    / "artifacts"
    / "explainability"
)

CSV_OUTPUT_PATH = (
    OUTPUT_DIRECTORY
    / "global_shap_business_importance.csv"
)

JSON_OUTPUT_PATH = (
    OUTPUT_DIRECTORY
    / "global_shap_business_explanation.json"
)


# ============================================================
# CONFIGURATION
# ============================================================


SAMPLE_SIZE = 1000
TOP_N = 10
RANDOM_STATE = 42


# ============================================================
# SCRIPT
# ============================================================


def main():
    print(
        "=" * 70
    )

    print(
        "PredictAI - Explicabilité SHAP globale"
    )

    print(
        "=" * 70
    )

    print()

    # --------------------------------------------------------
    # DATASET
    # --------------------------------------------------------

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Dataset introuvable : "
            f"{DATASET_PATH}"
        )

    print(
        "Dataset :",
        DATASET_PATH,
    )

    dataframe = pd.read_csv(
        DATASET_PATH
    )

    print(
        "Nombre de clients :",
        len(dataframe),
    )

    print(
        "Échantillon SHAP :",
        min(
            SAMPLE_SIZE,
            len(dataframe),
        ),
    )

    print()

    # --------------------------------------------------------
    # EXPLICATION
    # --------------------------------------------------------

    result = (
        explain_global_churn(
            dataframe,
            sample_size=(
                SAMPLE_SIZE
            ),
            top_n=TOP_N,
            random_state=(
                RANDOM_STATE
            ),
        )
    )

    # --------------------------------------------------------
    # DOSSIER
    # --------------------------------------------------------

    OUTPUT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    # --------------------------------------------------------
    # CSV MÉTIER
    # --------------------------------------------------------

    csv_rows = []

    for feature in (
        result[
            "features"
        ]
    ):
        csv_rows.append(
            {
                "Rank": (
                    feature[
                        "rank"
                    ]
                ),
                "Feature": (
                    feature[
                        "feature"
                    ]
                ),
                "Label": (
                    feature[
                        "label"
                    ]
                ),
                "MeanAbsSHAP": (
                    feature[
                        "mean_absolute_shap"
                    ]
                ),
                "MeanSignedSHAP": (
                    feature[
                        "mean_signed_shap"
                    ]
                ),
                "RelativeImportancePercent": (
                    feature[
                        "relative_importance_percent"
                    ]
                ),
                "TechnicalFeatureCount": (
                    feature[
                        "technical_feature_count"
                    ]
                ),
                "IsEngineered": (
                    feature[
                        "is_engineered"
                    ]
                ),
            }
        )

    output_dataframe = (
        pd.DataFrame(
            csv_rows
        )
    )

    output_dataframe.to_csv(
        CSV_OUTPUT_PATH,
        index=False,
        encoding="utf-8",
    )

    # --------------------------------------------------------
    # JSON COMPLET
    # --------------------------------------------------------

    with JSON_OUTPUT_PATH.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2,
        )

    # --------------------------------------------------------
    # RÉSULTAT TERMINAL
    # --------------------------------------------------------

    print(
        "Modèle :",
        result[
            "model_name"
        ],
    )

    print(
        "Version :",
        result[
            "model_version"
        ],
    )

    print(
        "Variables métier :",
        result[
            "feature_count"
        ],
    )

    print(
        "Variables techniques :",
        result[
            "transformed_feature_count"
        ],
    )

    print()

    print(
        "TOP FACTEURS GLOBAUX"
    )

    print(
        "-" * 70
    )

    for feature in (
        result[
            "top_features"
        ]
    ):
        print(
            (
                f"{feature['rank']:>2}. "
                f"{feature['label']:<38} "
                f"{feature['relative_importance_percent']:>6.2f}%"
            )
        )

    print()

    print(
        "CSV :",
        CSV_OUTPUT_PATH,
    )

    print(
        "JSON :",
        JSON_OUTPUT_PATH,
    )

    print()

    print(
        "Terminé."
    )


if __name__ == "__main__":
    main()