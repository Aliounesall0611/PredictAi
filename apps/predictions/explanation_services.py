from __future__ import annotations

from typing import Any

from apps.ml_engine.exceptions import MLEngineError
from apps.ml_engine.explainability import (
    explain_churn_prediction,
)


# ============================================================
# VERSION DU FORMAT D'EXPLICATION
# ============================================================


EXPLANATION_SCHEMA_VERSION = 1


# Tolérance utilisée pour comparer
# les valeurs flottantes calculées
# indépendamment par le moteur de prédiction
# et par le moteur SHAP.
FLOAT_TOLERANCE = 1e-6


# ============================================================
# VALIDATION DE COHÉRENCE
# ============================================================


def _validate_explanation_consistency(
    *,
    explanation: dict[str, Any],
    prediction_result: dict[str, Any],
) -> None:
    """
    Vérifie que l'explication SHAP correspond
    bien à la prédiction qui va être sauvegardée.

    PredictAI calcule actuellement la prédiction
    et l'explication séparément. Les deux doivent
    donc provenir du même modèle et produire
    exactement la même décision.
    """

    # --------------------------------------------------------
    # NOM DU MODÈLE
    # --------------------------------------------------------

    if (
        str(
            explanation["model_name"]
        )
        != str(
            prediction_result["model_name"]
        )
    ):
        raise MLEngineError(
            "Incohérence entre le modèle "
            "de prédiction et le modèle SHAP."
        )

    # --------------------------------------------------------
    # VERSION DU MODÈLE
    # --------------------------------------------------------

    if (
        str(
            explanation["model_version"]
        )
        != str(
            prediction_result["model_version"]
        )
    ):
        raise MLEngineError(
            "Incohérence entre la version "
            "du modèle de prédiction et "
            "celle de l'explication SHAP."
        )

    # --------------------------------------------------------
    # DÉCISION
    # --------------------------------------------------------

    if (
        int(
            explanation["prediction"]
        )
        != int(
            prediction_result["prediction"]
        )
    ):
        raise MLEngineError(
            "La décision de l'explication SHAP "
            "ne correspond pas à la prédiction."
        )

    # --------------------------------------------------------
    # PROBABILITÉ
    # --------------------------------------------------------

    probability_difference = abs(
        float(
            explanation[
                "churn_probability"
            ]
        )
        - float(
            prediction_result[
                "churn_probability"
            ]
        )
    )

    if (
        probability_difference
        > FLOAT_TOLERANCE
    ):
        raise MLEngineError(
            "La probabilité expliquée par SHAP "
            "ne correspond pas à la probabilité "
            "de la prédiction."
        )

    # --------------------------------------------------------
    # SEUIL
    # --------------------------------------------------------

    threshold_difference = abs(
        float(
            explanation["threshold"]
        )
        - float(
            prediction_result["threshold"]
        )
    )

    if (
        threshold_difference
        > FLOAT_TOLERANCE
    ):
        raise MLEngineError(
            "Le seuil de décision de "
            "l'explication SHAP ne correspond "
            "pas à celui de la prédiction."
        )


# ============================================================
# SNAPSHOT PERSISTANT
# ============================================================


def build_prediction_explanation_snapshot(
    *,
    customer_data: dict[str, Any],
    prediction_result: dict[str, Any],
) -> dict[str, Any]:
    """
    Génère puis prépare l'explication SHAP
    qui sera stockée dans Prediction.explanation.

    Le contenu sauvegardé constitue un snapshot :
    une ancienne prédiction conservera ainsi
    l'explication produite avec la version du
    modèle utilisée lors de sa création.
    """

    explanation = (
        explain_churn_prediction(
            customer_data,
            top_n=5,
        )
    )

    _validate_explanation_consistency(
        explanation=explanation,
        prediction_result=prediction_result,
    )

    return {
        "schema_version": (
            EXPLANATION_SCHEMA_VERSION
        ),
        "method": explanation[
            "method"
        ],
        "model_name": explanation[
            "model_name"
        ],
        "model_version": explanation[
            "model_version"
        ],
        "prediction": explanation[
            "prediction"
        ],
        "prediction_label": explanation[
            "prediction_label"
        ],
        "churn_probability": explanation[
            "churn_probability"
        ],
        "churn_probability_percent": (
            explanation[
                "churn_probability_percent"
            ]
        ),
        "threshold": explanation[
            "threshold"
        ],

        # ----------------------------------------------------
        # DONNÉES TECHNIQUES SHAP
        # ----------------------------------------------------

        "base_value": explanation[
            "base_value"
        ],
        "raw_model_output": explanation[
            "raw_model_output"
        ],
        "reconstructed_probability": (
            explanation[
                "reconstructed_probability"
            ]
        ),
        "reconstructed_probability_percent": (
            explanation[
                "reconstructed_probability_percent"
            ]
        ),

        # ----------------------------------------------------
        # INFORMATIONS SUR LES FEATURES
        # ----------------------------------------------------

        "feature_count": explanation[
            "feature_count"
        ],
        "transformed_feature_count": (
            explanation[
                "transformed_feature_count"
            ]
        ),

        # ----------------------------------------------------
        # EXPLICATION MÉTIER
        # ----------------------------------------------------

        "top_factors": explanation[
            "top_factors"
        ],
        "factors": explanation[
            "factors"
        ],
    }