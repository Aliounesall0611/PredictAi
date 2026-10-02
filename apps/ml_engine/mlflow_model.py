from __future__ import annotations

from typing import Any

import joblib
import mlflow
import numpy as np
import pandas as pd

from .features import (
    MODEL_INPUT_COLUMNS,
    prepare_features,
)


# ============================================================
# SORTIES PUBLIQUES DU MODÈLE MLFLOW
# ============================================================


MODEL_OUTPUT_COLUMNS = [
    "prediction",
    "prediction_label",
    "churn_probability",
    "churn_probability_percent",
    "threshold",
    "model_name",
    "model_version",
]


# ============================================================
# MODÈLE PYFUNC PREDICTAI
# ============================================================


class PredictAIChurnPyFuncModel(
    mlflow.pyfunc.PythonModel
):
    """
    Modèle MLflow exécutable représentant
    le moteur de churn PredictAI.

    Entrée :
        19 variables client brutes.

    Chaîne :

        19 variables brutes
            ↓
        prepare_features()
            ↓
        22 variables métier
            ↓
        pipeline sklearn
            ↓
        53 variables techniques
            ↓
        XGBoost
            ↓
        probabilité de churn
            ↓
        seuil métier
            ↓
        Churn / No Churn
    """

    def __init__(self) -> None:
        super().__init__()

        self.pipeline = None
        self.threshold: float | None = None
        self.model_name: str | None = None
        self.model_version: str | None = None

    # ========================================================
    # CHARGEMENT MLFLOW
    # ========================================================

    def load_context(
        self,
        context: (
            mlflow.pyfunc.PythonModelContext
        ),
    ) -> None:
        """
        Charge le bundle joblib embarqué
        comme artefact du modèle MLflow.
        """

        model_bundle_path = (
            context.artifacts.get(
                "model_bundle"
            )
        )

        if not model_bundle_path:
            raise RuntimeError(
                "L'artefact MLflow "
                "'model_bundle' est absent."
            )

        self._load_bundle(
            model_bundle_path
        )

    # ========================================================
    # CHARGEMENT DU BUNDLE
    # ========================================================

    def _load_bundle(
        self,
        model_bundle_path: str,
    ) -> None:
        """
        Charge et valide le bundle PredictAI.
        """

        try:
            bundle = joblib.load(
                model_bundle_path
            )

        except Exception as exc:
            raise RuntimeError(
                "Impossible de charger "
                "le bundle PredictAI."
            ) from exc

        if not isinstance(
            bundle,
            dict,
        ):
            raise RuntimeError(
                "Le bundle PredictAI doit "
                "être un dictionnaire."
            )

        required_keys = {
            "model",
            "threshold",
            "model_name",
            "version",
        }

        missing_keys = (
            required_keys
            - set(
                bundle.keys()
            )
        )

        if missing_keys:
            missing_text = ", ".join(
                sorted(
                    missing_keys
                )
            )

            raise RuntimeError(
                "Bundle PredictAI incomplet. "
                "Clés manquantes : "
                f"{missing_text}"
            )

        pipeline = bundle[
            "model"
        ]

        if not hasattr(
            pipeline,
            "predict_proba",
        ):
            raise RuntimeError(
                "Le modèle PredictAI chargé "
                "ne possède pas predict_proba()."
            )

        threshold = float(
            bundle[
                "threshold"
            ]
        )

        if not (
            0.0
            <= threshold
            <= 1.0
        ):
            raise RuntimeError(
                "Le seuil PredictAI doit "
                "être compris entre 0 et 1."
            )

        self.pipeline = (
            pipeline
        )

        self.threshold = (
            threshold
        )

        self.model_name = str(
            bundle[
                "model_name"
            ]
        )

        self.model_version = str(
            bundle[
                "version"
            ]
        )

    # ========================================================
    # VALIDATION DES ENTRÉES
    # ========================================================

    @staticmethod
    def _prepare_model_input(
        model_input: Any,
    ) -> pd.DataFrame:
        """
        Garantit la présence des 19 variables
        brutes attendues par PredictAI.
        """

        if isinstance(
            model_input,
            pd.DataFrame,
        ):
            dataframe = (
                model_input.copy()
            )

        else:
            try:
                dataframe = pd.DataFrame(
                    model_input
                )

            except Exception as exc:
                raise ValueError(
                    "L'entrée du modèle MLflow "
                    "doit pouvoir être convertie "
                    "en DataFrame pandas."
                ) from exc

        if dataframe.empty:
            raise ValueError(
                "Le modèle MLflow a reçu "
                "un jeu de données vide."
            )

        required_columns = list(
            MODEL_INPUT_COLUMNS
        )

        missing_columns = [
            column
            for column
            in required_columns
            if column
            not in dataframe.columns
        ]

        if missing_columns:
            raise ValueError(
                "Colonnes obligatoires "
                "manquantes : "
                + ", ".join(
                    missing_columns
                )
            )

        return (
            dataframe[
                required_columns
            ]
            .copy()
        )

    # ========================================================
    # PRÉDICTION
    # ========================================================

    def predict(
        self,
        context: (
            mlflow.pyfunc.PythonModelContext
            | None
        ),
        model_input: pd.DataFrame,
        params: dict[str, Any] | None = None,
    ) -> pd.DataFrame:
        """
        Exécute une ou plusieurs prédictions.
        """

        if (
            self.pipeline is None
            or self.threshold is None
            or self.model_name is None
            or self.model_version is None
        ):
            raise RuntimeError(
                "Le modèle PredictAI MLflow "
                "n'a pas été correctement chargé."
            )

        # ----------------------------------------------------
        # DONNÉES BRUTES
        # ----------------------------------------------------

        raw_dataframe = (
            self._prepare_model_input(
                model_input
            )
        )

        # ----------------------------------------------------
        # FEATURE ENGINEERING
        # ----------------------------------------------------

        try:
            features = (
                prepare_features(
                    raw_dataframe
                )
            )

        except Exception as exc:
            raise ValueError(
                "Impossible de préparer "
                "les données client pour "
                "la prédiction PredictAI."
            ) from exc

        # ----------------------------------------------------
        # PIPELINE ML
        # ----------------------------------------------------

        try:
            probabilities = (
                self.pipeline
                .predict_proba(
                    features
                )
            )

        except Exception as exc:
            raise RuntimeError(
                "Impossible d'exécuter "
                "le pipeline PredictAI."
            ) from exc

        probabilities = np.asarray(
            probabilities,
            dtype=float,
        )

        # ----------------------------------------------------
        # VALIDATION SORTIE
        # ----------------------------------------------------

        if probabilities.ndim != 2:
            raise RuntimeError(
                "predict_proba() doit "
                "retourner une matrice 2D."
            )

        if (
            probabilities.shape[0]
            != len(
                raw_dataframe
            )
        ):
            raise RuntimeError(
                "Le nombre de probabilités "
                "ne correspond pas au nombre "
                "de clients."
            )

        if (
            probabilities.shape[1]
            < 2
        ):
            raise RuntimeError(
                "Le modèle doit fournir "
                "la probabilité de la "
                "classe Churn."
            )

        # ----------------------------------------------------
        # PROBABILITÉ DE CHURN
        # ----------------------------------------------------

        churn_probabilities = (
            probabilities[
                :,
                1,
            ]
        )

        # ----------------------------------------------------
        # SEUIL DE DÉCISION
        # ----------------------------------------------------

        predictions = (
            churn_probabilities
            >= self.threshold
        ).astype(
            int
        )

        prediction_labels = np.where(
            predictions == 1,
            "Churn",
            "No Churn",
        )

        # ----------------------------------------------------
        # RÉSULTAT
        # ----------------------------------------------------

        result = pd.DataFrame(
            {
                "prediction": (
                    predictions
                ),
                "prediction_label": (
                    prediction_labels
                ),
                "churn_probability": (
                    churn_probabilities
                ),
                "churn_probability_percent": (
                    np.round(
                        churn_probabilities
                        * 100,
                        2,
                    )
                ),
                "threshold": (
                    np.full(
                        len(
                            raw_dataframe
                        ),
                        self.threshold,
                        dtype=float,
                    )
                ),
                "model_name": (
                    np.full(
                        len(
                            raw_dataframe
                        ),
                        self.model_name,
                        dtype=object,
                    )
                ),
                "model_version": (
                    np.full(
                        len(
                            raw_dataframe
                        ),
                        self.model_version,
                        dtype=object,
                    )
                ),
            }
        )

        return result[
            MODEL_OUTPUT_COLUMNS
        ]