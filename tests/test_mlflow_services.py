from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
from django.test import override_settings

from apps.ml_engine import services as ml_services
from apps.ml_engine.exceptions import (
    MLEngineError,
    ModelNotFoundError,
)


# ============================================================
# DONNÉES CLIENT VALIDES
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
# FAUX PIPELINE
# ============================================================


class FakePipeline:
    """
    Faux pipeline compatible avec le contrat
    PredictAI.

    Il expose predict_proba() comme un vrai
    pipeline sklearn.
    """

    def __init__(
        self,
        probability: float = 0.82,
    ):
        self.probability = float(
            probability
        )

    def predict_proba(
        self,
        features,
    ):
        probability = float(
            self.probability
        )

        row_count = len(
            features
        )

        return np.array(
            [
                [
                    1.0 - probability,
                    probability,
                ]
                for _ in range(
                    row_count
                )
            ],
            dtype=float,
        )


# ============================================================
# FAUX PYTHONMODEL MLFLOW
# ============================================================


class FakePythonModel:
    """
    Représente le PythonModel contenu
    dans le modèle PyFunc MLflow.
    """

    def __init__(
        self,
        *,
        probability: float = 0.82,
        threshold: float = 0.30,
        model_name: str = "XGBoost Tuned",
        model_version: str = "1.0.0",
    ):
        self.pipeline = FakePipeline(
            probability=probability
        )

        self.threshold = float(
            threshold
        )

        self.model_name = str(
            model_name
        )

        self.model_version = str(
            model_version
        )


# ============================================================
# FAUX MODÈLE PYFUNC MLFLOW
# ============================================================


class FakeLoadedMlflowModel:
    """
    Faux mlflow.pyfunc.PyFuncModel.

    Il fournit :
    - predict()
    - unwrap_python_model()
    """

    def __init__(
        self,
        *,
        probability: float = 0.82,
        threshold: float = 0.30,
        model_name: str = "XGBoost Tuned",
        model_version: str = "1.0.0",
    ):
        self.probability = float(
            probability
        )

        self.threshold = float(
            threshold
        )

        self.model_name = str(
            model_name
        )

        self.model_version = str(
            model_version
        )

        self.python_model = (
            FakePythonModel(
                probability=(
                    self.probability
                ),
                threshold=(
                    self.threshold
                ),
                model_name=(
                    self.model_name
                ),
                model_version=(
                    self.model_version
                ),
            )
        )

    def predict(
        self,
        model_input,
    ):
        prediction = int(
            self.probability
            >= self.threshold
        )

        prediction_label = (
            "Churn"
            if prediction == 1
            else "No Churn"
        )

        return pd.DataFrame(
            [
                {
                    "prediction": (
                        prediction
                    ),
                    "prediction_label": (
                        prediction_label
                    ),
                    "churn_probability": (
                        self.probability
                    ),
                    "churn_probability_percent": (
                        round(
                            self.probability
                            * 100,
                            2,
                        )
                    ),
                    "threshold": (
                        self.threshold
                    ),
                    "model_name": (
                        self.model_name
                    ),
                    "model_version": (
                        self.model_version
                    ),
                }
            ]
        )

    def unwrap_python_model(
        self,
    ):
        return (
            self.python_model
        )


# ============================================================
# NETTOYAGE DES CACHES ENTRE TESTS
# ============================================================


@pytest.fixture(
    autouse=True
)
def clear_ml_caches_between_tests():
    """
    Chaque test commence et termine
    avec des caches ML vides.

    On utilise directement les fonctions
    présentes dans le module services afin
    d'éviter toute référence périmée.
    """

    ml_services.load_local_model_bundle.cache_clear()
    ml_services.load_mlflow_model.cache_clear()

    yield

    ml_services.load_local_model_bundle.cache_clear()
    ml_services.load_mlflow_model.cache_clear()


# ============================================================
# SOURCE DU MODÈLE
# ============================================================


@override_settings(
    PREDICTAI_MODEL_SOURCE="local"
)
def test_model_source_can_be_local():
    assert (
        ml_services.get_model_source()
        == "local"
    )


@override_settings(
    PREDICTAI_MODEL_SOURCE="mlflow"
)
def test_model_source_can_be_mlflow():
    assert (
        ml_services.get_model_source()
        == "mlflow"
    )


@override_settings(
    PREDICTAI_MODEL_SOURCE="unknown"
)
def test_invalid_model_source_is_rejected():
    with pytest.raises(
        MLEngineError
    ):
        ml_services.get_model_source()


# ============================================================
# CONFIGURATION DU FALLBACK
# ============================================================


@override_settings(
    PREDICTAI_MLFLOW_FALLBACK_TO_LOCAL=True
)
def test_local_fallback_can_be_enabled():
    assert (
        ml_services.is_local_fallback_enabled()
        is True
    )


@override_settings(
    PREDICTAI_MLFLOW_FALLBACK_TO_LOCAL=False
)
def test_local_fallback_can_be_disabled():
    assert (
        ml_services.is_local_fallback_enabled()
        is False
    )


# ============================================================
# PRÉDICTION LOCALE
# ============================================================


@override_settings(
    PREDICTAI_MODEL_SOURCE="local"
)
def test_local_source_uses_local_bundle():
    fake_bundle = {
        "model": FakePipeline(
            probability=0.82
        ),
        "threshold": 0.30,
        "model_name": "XGBoost Tuned",
        "version": "1.0.0",
    }

    fake_features = pd.DataFrame(
        {
            "feature": [
                1.0
            ],
        }
    )

    with patch.object(
        ml_services,
        "prepare_features",
        return_value=(
            fake_features
        ),
    ), patch.object(
        ml_services,
        "load_local_model_bundle",
        return_value=(
            fake_bundle
        ),
    ) as mocked_local_bundle:

        result = (
            ml_services.predict_churn(
                VALID_CUSTOMER
            )
        )

    mocked_local_bundle.assert_called_once()

    assert (
        result[
            "prediction"
        ]
        == 1
    )

    assert (
        result[
            "prediction_label"
        ]
        == "Churn"
    )

    assert (
        result[
            "churn_probability"
        ]
        == pytest.approx(
            0.82
        )
    )

    assert (
        result[
            "churn_probability_percent"
        ]
        == pytest.approx(
            82.0
        )
    )

    assert (
        result[
            "threshold"
        ]
        == pytest.approx(
            0.30
        )
    )

    assert (
        result[
            "model_name"
        ]
        == "XGBoost Tuned"
    )

    assert (
        result[
            "model_version"
        ]
        == "1.0.0"
    )


# ============================================================
# PRÉDICTION MLFLOW
# ============================================================


@override_settings(
    PREDICTAI_MODEL_SOURCE="mlflow",
    PREDICTAI_MLFLOW_FALLBACK_TO_LOCAL=True,
)
def test_mlflow_source_uses_pyfunc_model():
    fake_model = (
        FakeLoadedMlflowModel(
            probability=0.82,
            threshold=0.30,
        )
    )

    fake_features = pd.DataFrame(
        {
            "feature": [
                1.0
            ],
        }
    )

    with patch.object(
        ml_services,
        "prepare_features",
        return_value=(
            fake_features
        ),
    ), patch.object(
        ml_services,
        "load_mlflow_model",
        return_value=(
            fake_model
        ),
    ) as mocked_mlflow_loader:

        result = (
            ml_services.predict_churn(
                VALID_CUSTOMER
            )
        )

    mocked_mlflow_loader.assert_called_once()

    assert (
        result[
            "prediction"
        ]
        == 1
    )

    assert (
        result[
            "prediction_label"
        ]
        == "Churn"
    )

    assert (
        result[
            "churn_probability"
        ]
        == pytest.approx(
            0.82
        )
    )

    assert (
        result[
            "churn_probability_percent"
        ]
        == pytest.approx(
            82.0
        )
    )

    assert (
        result[
            "threshold"
        ]
        == pytest.approx(
            0.30
        )
    )

    assert (
        result[
            "model_name"
        ]
        == "XGBoost Tuned"
    )

    assert (
        result[
            "model_version"
        ]
        == "1.0.0"
    )


# ============================================================
# SORTIE MLFLOW VALIDE
# ============================================================


def test_valid_mlflow_output_is_normalized():
    dataframe = pd.DataFrame(
        [
            {
                "prediction": 1,
                "prediction_label": (
                    "Churn"
                ),
                "churn_probability": (
                    0.82
                ),
                "churn_probability_percent": (
                    82.0
                ),
                "threshold": 0.30,
                "model_name": (
                    "XGBoost Tuned"
                ),
                "model_version": (
                    "1.0.0"
                ),
            }
        ]
    )

    result = (
        ml_services
        ._normalize_mlflow_result(
            dataframe
        )
    )

    assert (
        result[
            "prediction"
        ]
        == 1
    )

    assert (
        result[
            "prediction_label"
        ]
        == "Churn"
    )

    assert (
        result[
            "churn_probability"
        ]
        == pytest.approx(
            0.82
        )
    )


# ============================================================
# COLONNES OBLIGATOIRES
# ============================================================


def test_mlflow_output_requires_all_columns():
    dataframe = pd.DataFrame(
        [
            {
                "prediction": 1,
                "prediction_label": (
                    "Churn"
                ),
            }
        ]
    )

    with pytest.raises(
        MLEngineError
    ):
        (
            ml_services
            ._normalize_mlflow_result(
                dataframe
            )
        )


# ============================================================
# CLASSE INVALIDE
# ============================================================


def test_mlflow_output_rejects_invalid_prediction():
    dataframe = pd.DataFrame(
        [
            {
                "prediction": 8,
                "prediction_label": (
                    "Churn"
                ),
                "churn_probability": (
                    0.82
                ),
                "churn_probability_percent": (
                    82.0
                ),
                "threshold": 0.30,
                "model_name": (
                    "XGBoost Tuned"
                ),
                "model_version": (
                    "1.0.0"
                ),
            }
        ]
    )

    with pytest.raises(
        MLEngineError
    ):
        (
            ml_services
            ._normalize_mlflow_result(
                dataframe
            )
        )


# ============================================================
# PROBABILITÉ INVALIDE
# ============================================================


def test_mlflow_output_rejects_invalid_probability():
    dataframe = pd.DataFrame(
        [
            {
                "prediction": 1,
                "prediction_label": (
                    "Churn"
                ),
                "churn_probability": (
                    1.50
                ),
                "churn_probability_percent": (
                    150.0
                ),
                "threshold": 0.30,
                "model_name": (
                    "XGBoost Tuned"
                ),
                "model_version": (
                    "1.0.0"
                ),
            }
        ]
    )

    with pytest.raises(
        MLEngineError
    ):
        (
            ml_services
            ._normalize_mlflow_result(
                dataframe
            )
        )


# ============================================================
# DÉCISION INCOHÉRENTE
# ============================================================


def test_mlflow_output_rejects_inconsistent_decision():
    dataframe = pd.DataFrame(
        [
            {
                "prediction": 0,
                "prediction_label": (
                    "No Churn"
                ),
                "churn_probability": (
                    0.82
                ),
                "churn_probability_percent": (
                    82.0
                ),
                "threshold": 0.30,
                "model_name": (
                    "XGBoost Tuned"
                ),
                "model_version": (
                    "1.0.0"
                ),
            }
        ]
    )

    with pytest.raises(
        MLEngineError
    ):
        (
            ml_services
            ._normalize_mlflow_result(
                dataframe
            )
        )


# ============================================================
# LABEL INCOHÉRENT
# ============================================================


def test_mlflow_output_rejects_inconsistent_label():
    dataframe = pd.DataFrame(
        [
            {
                "prediction": 1,
                "prediction_label": (
                    "No Churn"
                ),
                "churn_probability": (
                    0.82
                ),
                "churn_probability_percent": (
                    82.0
                ),
                "threshold": 0.30,
                "model_name": (
                    "XGBoost Tuned"
                ),
                "model_version": (
                    "1.0.0"
                ),
            }
        ]
    )

    with pytest.raises(
        MLEngineError
    ):
        (
            ml_services
            ._normalize_mlflow_result(
                dataframe
            )
        )


# ============================================================
# COMPATIBILITÉ MLFLOW ↔ SHAP
# ============================================================


def test_mlflow_bundle_exposes_underlying_pipeline():
    fake_model = (
        FakeLoadedMlflowModel(
            probability=0.82,
            threshold=0.30,
        )
    )

    with patch.object(
        ml_services,
        "load_mlflow_model",
        return_value=(
            fake_model
        ),
    ):
        bundle = (
            ml_services
            ._build_mlflow_bundle()
        )

    assert isinstance(
        bundle[
            "model"
        ],
        FakePipeline,
    )

    assert (
        bundle[
            "threshold"
        ]
        == pytest.approx(
            0.30
        )
    )

    assert (
        bundle[
            "model_name"
        ]
        == "XGBoost Tuned"
    )

    assert (
        bundle[
            "version"
        ]
        == "1.0.0"
    )


# ============================================================
# FALLBACK DU BUNDLE
# ============================================================


@override_settings(
    PREDICTAI_MODEL_SOURCE="mlflow",
    PREDICTAI_MLFLOW_FALLBACK_TO_LOCAL=True,
)
def test_bundle_falls_back_to_local_when_mlflow_is_unavailable():
    local_bundle = {
        "model": FakePipeline(
            probability=0.60
        ),
        "threshold": 0.30,
        "model_name": (
            "XGBoost Tuned"
        ),
        "version": "1.0.0",
    }

    with patch.object(
        ml_services,
        "_build_mlflow_bundle",
        side_effect=(
            ModelNotFoundError(
                "MLflow indisponible"
            )
        ),
    ), patch.object(
        ml_services,
        "load_local_model_bundle",
        return_value=(
            local_bundle
        ),
    ) as mocked_local_loader:

        result = (
            ml_services
            .load_model_bundle()
        )

    mocked_local_loader.assert_called_once()

    assert (
        result
        is local_bundle
    )


# ============================================================
# FALLBACK BUNDLE DÉSACTIVÉ
# ============================================================


@override_settings(
    PREDICTAI_MODEL_SOURCE="mlflow",
    PREDICTAI_MLFLOW_FALLBACK_TO_LOCAL=False,
)
def test_bundle_does_not_fallback_when_disabled():
    with patch.object(
        ml_services,
        "_build_mlflow_bundle",
        side_effect=(
            ModelNotFoundError(
                "MLflow indisponible"
            )
        ),
    ):
        with pytest.raises(
            ModelNotFoundError
        ):
            (
                ml_services
                .load_model_bundle()
            )


# ============================================================
# FALLBACK DE PRÉDICTION
# ============================================================


@override_settings(
    PREDICTAI_MODEL_SOURCE="mlflow",
    PREDICTAI_MLFLOW_FALLBACK_TO_LOCAL=True,
)
def test_prediction_falls_back_to_local_when_mlflow_cannot_load():
    fake_features = pd.DataFrame(
        {
            "feature": [
                1.0
            ],
        }
    )

    local_bundle = {
        "model": FakePipeline(
            probability=0.55
        ),
        "threshold": 0.30,
        "model_name": (
            "XGBoost Tuned"
        ),
        "version": "1.0.0",
    }

    with patch.object(
        ml_services,
        "prepare_features",
        return_value=(
            fake_features
        ),
    ), patch.object(
        ml_services,
        "_predict_churn_mlflow",
        side_effect=(
            ModelNotFoundError(
                "Registry indisponible"
            )
        ),
    ), patch.object(
        ml_services,
        "load_local_model_bundle",
        return_value=(
            local_bundle
        ),
    ) as mocked_local_loader:

        result = (
            ml_services.predict_churn(
                VALID_CUSTOMER
            )
        )

    mocked_local_loader.assert_called_once()

    assert (
        result[
            "prediction"
        ]
        == 1
    )

    assert (
        result[
            "prediction_label"
        ]
        == "Churn"
    )

    assert (
        result[
            "churn_probability"
        ]
        == pytest.approx(
            0.55
        )
    )


# ============================================================
# FALLBACK DE PRÉDICTION DÉSACTIVÉ
# ============================================================


@override_settings(
    PREDICTAI_MODEL_SOURCE="mlflow",
    PREDICTAI_MLFLOW_FALLBACK_TO_LOCAL=False,
)
def test_prediction_does_not_fallback_when_disabled():
    fake_features = pd.DataFrame(
        {
            "feature": [
                1.0
            ],
        }
    )

    with patch.object(
        ml_services,
        "prepare_features",
        return_value=(
            fake_features
        ),
    ), patch.object(
        ml_services,
        "_predict_churn_mlflow",
        side_effect=(
            ModelNotFoundError(
                "Registry indisponible"
            )
        ),
    ), patch.object(
        ml_services,
        "load_local_model_bundle",
    ) as mocked_local_loader:

        with pytest.raises(
            ModelNotFoundError
        ):
            (
                ml_services.predict_churn(
                    VALID_CUSTOMER
                )
            )

    mocked_local_loader.assert_not_called()


# ============================================================
# CACHE DU MODÈLE MLFLOW
# ============================================================


# ============================================================
# CACHE DU MODÈLE MLFLOW
# ============================================================


def test_mlflow_model_loader_is_cached():
    """
    Vérifie que le modèle MLflow n'est
    chargé qu'une seule fois au sein
    d'un même processus Python.
    """

    model_uri = (
        "models:/"
        "PredictAI-Churn-Model"
        "@champion"
    )

    fake_model = object()

    fake_settings = (
        SimpleNamespace(
            model_uri=(
                model_uri
            )
        )
    )

    ml_services.load_mlflow_model.cache_clear()

    try:

        with patch.object(
            ml_services,
            "get_mlflow_settings",
            return_value=(
                fake_settings
            ),
        ), patch.object(
            ml_services,
            "configure_mlflow_tracking",
            return_value=(
                "http://127.0.0.1:5050"
            ),
        ), patch.object(
            ml_services,
            "_load_mlflow_pyfunc_model",
            return_value=(
                fake_model
            ),
        ) as mocked_loader:

            # ------------------------------------------------
            # PREMIER APPEL
            # ------------------------------------------------
            #
            # Cache MISS :
            # le loader technique est appelé.
            # ------------------------------------------------

            first = (
                ml_services
                .load_mlflow_model()
            )

            # ------------------------------------------------
            # DEUXIÈME APPEL
            # ------------------------------------------------
            #
            # Cache HIT :
            # le loader ne doit plus
            # être appelé.
            # ------------------------------------------------

            second = (
                ml_services
                .load_mlflow_model()
            )

            assert (
                first
                is fake_model
            )

            assert (
                second
                is fake_model
            )

            assert (
                first
                is second
            )

            mocked_loader.assert_called_once_with(
                model_uri
            )

            cache_info = (
                ml_services
                .load_mlflow_model
                .cache_info()
            )

            assert (
                cache_info.misses
                == 1
            )

            assert (
                cache_info.hits
                == 1
            )

            assert (
                cache_info.currsize
                == 1
            )

    finally:
        ml_services.load_mlflow_model.cache_clear()


# ============================================================
# ERREUR DE CHARGEMENT MLFLOW
# ============================================================


def test_mlflow_load_error_is_wrapped():
    """
    Une erreur technique provenant du
    loader MLflow doit être convertie
    en ModelNotFoundError PredictAI.
    """

    model_uri = (
        "models:/"
        "PredictAI-Churn-Model"
        "@champion"
    )

    fake_settings = (
        SimpleNamespace(
            model_uri=(
                model_uri
            )
        )
    )

    ml_services.load_mlflow_model.cache_clear()

    try:

        with patch.object(
            ml_services,
            "get_mlflow_settings",
            return_value=(
                fake_settings
            ),
        ), patch.object(
            ml_services,
            "configure_mlflow_tracking",
            return_value=(
                "http://127.0.0.1:5050"
            ),
        ), patch.object(
            ml_services,
            "_load_mlflow_pyfunc_model",
            side_effect=(
                RuntimeError(
                    "Serveur MLflow indisponible"
                )
            ),
        ) as mocked_loader:

            with pytest.raises(
                ModelNotFoundError
            ):
                (
                    ml_services
                    .load_mlflow_model()
                )

            mocked_loader.assert_called_once_with(
                model_uri
            )

    finally:
        ml_services.load_mlflow_model.cache_clear()

