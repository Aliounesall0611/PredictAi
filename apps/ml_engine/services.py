from __future__ import annotations

import logging
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import mlflow
import pandas as pd
from django.conf import settings

from .exceptions import (
    InvalidPredictionInputError,
    MLEngineError,
    ModelNotFoundError,
)
from .features import prepare_features
from .mlflow_config import (
    configure_mlflow_tracking,
    get_mlflow_settings,
)


logger = logging.getLogger(
    __name__
)


# ============================================================
# SOURCES DU MODÈLE
# ============================================================


MODEL_SOURCE_LOCAL = (
    "local"
)

MODEL_SOURCE_MLFLOW = (
    "mlflow"
)

SUPPORTED_MODEL_SOURCES = {
    MODEL_SOURCE_LOCAL,
    MODEL_SOURCE_MLFLOW,
}


# ============================================================
# SOURCE ACTIVE
# ============================================================


def get_model_source() -> str:
    """
    Retourne la source de modèle configurée.

    Valeurs autorisées :
    - local
    - mlflow
    """

    source = str(
        getattr(
            settings,
            "PREDICTAI_MODEL_SOURCE",
            MODEL_SOURCE_LOCAL,
        )
    ).strip().lower()

    if (
        source
        not in SUPPORTED_MODEL_SOURCES
    ):
        raise MLEngineError(
            "Source de modèle PredictAI "
            "invalide : "
            f"{source!r}. "
            "Valeurs autorisées : "
            "'local' ou 'mlflow'."
        )

    return source


# ============================================================
# FALLBACK
# ============================================================


def is_local_fallback_enabled() -> bool:
    """
    Indique si PredictAI peut revenir
    automatiquement au modèle local
    lorsque MLflow est indisponible.
    """

    return bool(
        getattr(
            settings,
            (
                "PREDICTAI_MLFLOW_"
                "FALLBACK_TO_LOCAL"
            ),
            True,
        )
    )


# ============================================================
# VALIDATION DU BUNDLE
# ============================================================


def _validate_bundle(
    bundle: Any,
) -> dict[str, Any]:
    """
    Vérifie qu'un bundle possède
    le contrat attendu par PredictAI.
    """

    if not isinstance(
        bundle,
        dict,
    ):
        raise ModelNotFoundError(
            "Le bundle du modèle doit "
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
        raise ModelNotFoundError(
            "Bundle du modèle incomplet. "
            "Clés manquantes : "
            + ", ".join(
                sorted(
                    missing_keys
                )
            )
        )

    model = (
        bundle[
            "model"
        ]
    )

    if not hasattr(
        model,
        "predict_proba",
    ):
        raise ModelNotFoundError(
            "Le modèle chargé ne possède "
            "pas predict_proba()."
        )

    try:
        threshold = float(
            bundle[
                "threshold"
            ]
        )

    except (
        TypeError,
        ValueError,
    ) as exc:
        raise ModelNotFoundError(
            "Le seuil du modèle "
            "est invalide."
        ) from exc

    if not (
        math.isfinite(
            threshold
        )
        and 0.0
        <= threshold
        <= 1.0
    ):
        raise ModelNotFoundError(
            "Le seuil du modèle doit "
            "être compris entre 0 et 1."
        )

    return {
        "model": (
            model
        ),
        "threshold": (
            threshold
        ),
        "model_name": str(
            bundle[
                "model_name"
            ]
        ),
        "version": str(
            bundle[
                "version"
            ]
        ),
    }


# ============================================================
# BUNDLE LOCAL
# ============================================================


@lru_cache(
    maxsize=1
)
def load_local_model_bundle() -> dict[str, Any]:
    """
    Charge le bundle PredictAI historique
    depuis le fichier joblib local.

    Le cache évite de relire le fichier
    à chaque prédiction.
    """

    model_path = Path(
        settings.PREDICTAI_MODEL_PATH
    )

    if not (
        model_path.exists()
    ):
        raise ModelNotFoundError(
            "Modèle introuvable : "
            f"{model_path}"
        )

    try:
        bundle = (
            joblib.load(
                model_path
            )
        )

    except Exception as exc:
        raise ModelNotFoundError(
            "Impossible de charger "
            "le modèle local PredictAI : "
            f"{model_path}"
        ) from exc

    return (
        _validate_bundle(
            bundle
        )
    )


# ============================================================
# FRONTIÈRE TECHNIQUE MLFLOW
# ============================================================


def _load_mlflow_pyfunc_model(
    model_uri: str,
):
    """
    Frontière technique entre PredictAI
    et mlflow.pyfunc.load_model().

    Cette petite fonction permet notamment
    de tester le cache et les erreurs MLflow
    sans contacter réellement un serveur
    MLflow pendant les tests unitaires.
    """

    return (
        mlflow.pyfunc.load_model(
            model_uri
        )
    )


# ============================================================
# MODÈLE MLFLOW
# ============================================================


@lru_cache(
    maxsize=1
)
def load_mlflow_model():
    """
    Charge le modèle PyFunc depuis
    le MLflow Model Registry.

    URI habituelle :

        models:/PredictAI-Churn-Model@champion

    Le modèle est conservé en mémoire
    pendant toute la vie du processus
    Django ou Celery.
    """

    mlflow_settings = (
        get_mlflow_settings()
    )

    model_uri = (
        mlflow_settings.model_uri
    )

    configure_mlflow_tracking()

    try:
        return (
            _load_mlflow_pyfunc_model(
                model_uri
            )
        )

    except Exception as exc:
        raise ModelNotFoundError(
            "Impossible de charger "
            "le modèle MLflow PredictAI "
            f"depuis {model_uri}."
        ) from exc


# ============================================================
# BUNDLE DEPUIS MLFLOW
# ============================================================


def _build_mlflow_bundle() -> dict[str, Any]:
    """
    Reconstruit le contrat historique
    de load_model_bundle() depuis le
    PythonModel MLflow.

    Cela permet notamment à SHAP
    d'accéder au pipeline sous-jacent.
    """

    mlflow_model = (
        load_mlflow_model()
    )

    try:
        python_model = (
            mlflow_model
            .unwrap_python_model()
        )

    except Exception as exc:
        raise ModelNotFoundError(
            "Impossible d'accéder au "
            "PythonModel contenu dans "
            "le modèle MLflow."
        ) from exc

    pipeline = getattr(
        python_model,
        "pipeline",
        None,
    )

    threshold = getattr(
        python_model,
        "threshold",
        None,
    )

    model_name = getattr(
        python_model,
        "model_name",
        None,
    )

    model_version = getattr(
        python_model,
        "model_version",
        None,
    )

    if pipeline is None:
        raise ModelNotFoundError(
            "Le modèle MLflow ne contient "
            "pas le pipeline PredictAI."
        )

    if threshold is None:
        raise ModelNotFoundError(
            "Le modèle MLflow ne contient "
            "pas le seuil PredictAI."
        )

    if model_name is None:
        raise ModelNotFoundError(
            "Le modèle MLflow ne contient "
            "pas le nom du modèle."
        )

    if model_version is None:
        raise ModelNotFoundError(
            "Le modèle MLflow ne contient "
            "pas sa version applicative."
        )

    bundle = {
        "model": (
            pipeline
        ),
        "threshold": (
            threshold
        ),
        "model_name": (
            model_name
        ),
        "version": (
            model_version
        ),
    }

    return (
        _validate_bundle(
            bundle
        )
    )


# ============================================================
# BUNDLE ACTIF
# ============================================================


def load_model_bundle() -> dict[str, Any]:
    """
    Retourne le bundle correspondant
    à la source active.

    Cette fonction conserve l'interface
    historique utilisée notamment
    par SHAP.

    En mode MLflow, le pipeline interne
    du PythonModel est exposé à SHAP.

    Si MLflow est indisponible et que
    le fallback est activé, le modèle
    local est utilisé.
    """

    source = (
        get_model_source()
    )

    if (
        source
        == MODEL_SOURCE_LOCAL
    ):
        return (
            load_local_model_bundle()
        )

    try:
        return (
            _build_mlflow_bundle()
        )

    except ModelNotFoundError as exc:

        if not (
            is_local_fallback_enabled()
        ):
            raise

        logger.warning(
            (
                "MLflow indisponible pour "
                "load_model_bundle(). "
                "Fallback vers le modèle local."
            ),
            exc_info=exc,
        )

        return (
            load_local_model_bundle()
        )


# ============================================================
# INFORMATIONS DU MODÈLE
# ============================================================


def get_model_info() -> dict[str, Any]:
    """
    Retourne les principales informations
    du modèle actuellement utilisé.
    """

    bundle = (
        load_model_bundle()
    )

    return {
        "model_name": str(
            bundle[
                "model_name"
            ]
        ),
        "version": str(
            bundle[
                "version"
            ]
        ),
        "threshold": float(
            bundle[
                "threshold"
            ]
        ),
    }


# ============================================================
# PRÉDICTION LOCALE
# ============================================================


def _predict_churn_local(
    *,
    features: pd.DataFrame,
    bundle: dict[str, Any],
) -> dict[str, Any]:
    """
    Exécute la prédiction historique
    via le pipeline joblib.
    """

    model = (
        bundle[
            "model"
        ]
    )

    threshold = float(
        bundle[
            "threshold"
        ]
    )

    try:
        probabilities = (
            model.predict_proba(
                features
            )
        )

    except Exception as exc:
        raise MLEngineError(
            "Impossible d'exécuter "
            "le modèle local PredictAI."
        ) from exc

    try:
        churn_probability = float(
            probabilities[
                0,
                1,
            ]
        )

    except (
        IndexError,
        TypeError,
        ValueError,
    ) as exc:
        raise MLEngineError(
            "Le modèle local a retourné "
            "des probabilités invalides."
        ) from exc

    if not (
        math.isfinite(
            churn_probability
        )
        and 0.0
        <= churn_probability
        <= 1.0
    ):
        raise MLEngineError(
            "La probabilité retournée "
            "par le modèle local "
            "est invalide."
        )

    prediction = int(
        churn_probability
        >= threshold
    )

    return {
        "prediction": (
            prediction
        ),
        "prediction_label": (
            "Churn"
            if prediction == 1
            else "No Churn"
        ),
        "churn_probability": (
            churn_probability
        ),
        "churn_probability_percent": (
            round(
                churn_probability
                * 100,
                2,
            )
        ),
        "threshold": (
            threshold
        ),
        "model_name": str(
            bundle[
                "model_name"
            ]
        ),
        "model_version": str(
            bundle[
                "version"
            ]
        ),
    }


# ============================================================
# NORMALISATION SORTIE MLFLOW
# ============================================================


def _normalize_mlflow_result(
    prediction_result: Any,
) -> dict[str, Any]:
    """
    Vérifie que le PyFunc MLflow respecte
    exactement le contrat PredictAI.
    """

    if not isinstance(
        prediction_result,
        pd.DataFrame,
    ):
        raise MLEngineError(
            "Le modèle MLflow doit "
            "retourner un DataFrame pandas."
        )

    if (
        len(
            prediction_result
        )
        != 1
    ):
        raise MLEngineError(
            "Une prédiction PredictAI "
            "doit retourner exactement "
            "une ligne."
        )

    required_columns = {
        "prediction",
        "prediction_label",
        "churn_probability",
        "churn_probability_percent",
        "threshold",
        "model_name",
        "model_version",
    }

    missing_columns = (
        required_columns
        - set(
            prediction_result.columns
        )
    )

    if missing_columns:
        raise MLEngineError(
            "Sortie MLflow incomplète. "
            "Colonnes manquantes : "
            + ", ".join(
                sorted(
                    missing_columns
                )
            )
        )

    row = (
        prediction_result
        .iloc[
            0
        ]
    )

    try:
        prediction = int(
            row[
                "prediction"
            ]
        )

        churn_probability = float(
            row[
                "churn_probability"
            ]
        )

        churn_probability_percent = float(
            row[
                "churn_probability_percent"
            ]
        )

        threshold = float(
            row[
                "threshold"
            ]
        )

        prediction_label = str(
            row[
                "prediction_label"
            ]
        )

        model_name = str(
            row[
                "model_name"
            ]
        )

        model_version = str(
            row[
                "model_version"
            ]
        )

    except (
        TypeError,
        ValueError,
    ) as exc:
        raise MLEngineError(
            "La sortie du modèle MLflow "
            "contient des valeurs invalides."
        ) from exc

    # --------------------------------------------------------
    # PROBABILITÉ
    # --------------------------------------------------------

    if not (
        math.isfinite(
            churn_probability
        )
        and 0.0
        <= churn_probability
        <= 1.0
    ):
        raise MLEngineError(
            "La probabilité MLflow "
            "est invalide."
        )

    # --------------------------------------------------------
    # POURCENTAGE
    # --------------------------------------------------------

    if not (
        math.isfinite(
            churn_probability_percent
        )
        and 0.0
        <= churn_probability_percent
        <= 100.0
    ):
        raise MLEngineError(
            "Le pourcentage de probabilité "
            "MLflow est invalide."
        )

    expected_percent = round(
        churn_probability
        * 100,
        2,
    )

    if not math.isclose(
        churn_probability_percent,
        expected_percent,
        rel_tol=0.0,
        abs_tol=1e-9,
    ):
        raise MLEngineError(
            "Incohérence entre la "
            "probabilité MLflow et "
            "son pourcentage."
        )

    # --------------------------------------------------------
    # SEUIL
    # --------------------------------------------------------

    if not (
        math.isfinite(
            threshold
        )
        and 0.0
        <= threshold
        <= 1.0
    ):
        raise MLEngineError(
            "Le seuil MLflow "
            "est invalide."
        )

    # --------------------------------------------------------
    # CLASSE
    # --------------------------------------------------------

    if (
        prediction
        not in {
            0,
            1,
        }
    ):
        raise MLEngineError(
            "La classe retournée par "
            "MLflow doit être 0 ou 1."
        )

    expected_prediction = int(
        churn_probability
        >= threshold
    )

    if (
        prediction
        != expected_prediction
    ):
        raise MLEngineError(
            "Incohérence entre la "
            "probabilité MLflow, "
            "le seuil et la classe prédite."
        )

    # --------------------------------------------------------
    # LABEL
    # --------------------------------------------------------

    expected_label = (
        "Churn"
        if prediction == 1
        else "No Churn"
    )

    if (
        prediction_label
        != expected_label
    ):
        raise MLEngineError(
            "Incohérence entre la classe "
            "MLflow et son libellé."
        )

    # --------------------------------------------------------
    # MÉTADONNÉES
    # --------------------------------------------------------

    if not (
        model_name.strip()
    ):
        raise MLEngineError(
            "Le nom du modèle MLflow "
            "est vide."
        )

    if not (
        model_version.strip()
    ):
        raise MLEngineError(
            "La version du modèle MLflow "
            "est vide."
        )

    return {
        "prediction": (
            prediction
        ),
        "prediction_label": (
            prediction_label
        ),
        "churn_probability": (
            churn_probability
        ),
        "churn_probability_percent": (
            churn_probability_percent
        ),
        "threshold": (
            threshold
        ),
        "model_name": (
            model_name
        ),
        "model_version": (
            model_version
        ),
    }


# ============================================================
# PRÉDICTION MLFLOW
# ============================================================


def _predict_churn_mlflow(
    dataframe: pd.DataFrame,
) -> dict[str, Any]:
    """
    Exécute la prédiction via le modèle
    enregistré dans MLflow.
    """

    model = (
        load_mlflow_model()
    )

    try:
        prediction_result = (
            model.predict(
                dataframe
            )
        )

    except Exception as exc:
        raise MLEngineError(
            "Le modèle MLflow PredictAI "
            "n'a pas pu exécuter "
            "la prédiction."
        ) from exc

    return (
        _normalize_mlflow_result(
            prediction_result
        )
    )


# ============================================================
# PRÉDICTION PUBLIQUE
# ============================================================


def predict_churn(
    customer_data: dict[str, Any],
) -> dict[str, Any]:
    """
    Calcule le risque de churn.

    Selon PREDICTAI_MODEL_SOURCE :

    local
        Utilise le bundle joblib.

    mlflow
        Utilise le Model Registry.

    Le contrat public historique de
    predict_churn() est conservé.
    """

    if not isinstance(
        customer_data,
        dict,
    ):
        raise InvalidPredictionInputError(
            "customer_data doit être "
            "un dictionnaire Python."
        )

    dataframe = pd.DataFrame(
        [
            customer_data
        ]
    )

    # --------------------------------------------------------
    # VALIDATION + FEATURE ENGINEERING
    # --------------------------------------------------------
    #
    # Même en mode MLflow, cette validation
    # est exécutée afin de préserver les
    # règles et erreurs historiques de
    # PredictAI.
    #
    # Le PyFunc MLflow reçoit ensuite les
    # données brutes et refait son propre
    # feature engineering.
    # --------------------------------------------------------

    features = (
        prepare_features(
            dataframe
        )
    )

    source = (
        get_model_source()
    )

    # ========================================================
    # MODE LOCAL
    # ========================================================

    if (
        source
        == MODEL_SOURCE_LOCAL
    ):
        return (
            _predict_churn_local(
                features=(
                    features
                ),
                bundle=(
                    load_local_model_bundle()
                ),
            )
        )

    # ========================================================
    # MODE MLFLOW
    # ========================================================

    try:
        return (
            _predict_churn_mlflow(
                dataframe
            )
        )

    except ModelNotFoundError as exc:

        if not (
            is_local_fallback_enabled()
        ):
            raise

        logger.warning(
            (
                "MLflow indisponible "
                "pendant la prédiction. "
                "Fallback vers le modèle "
                "local PredictAI."
            ),
            exc_info=exc,
        )

        return (
            _predict_churn_local(
                features=(
                    features
                ),
                bundle=(
                    load_local_model_bundle()
                ),
            )
        )


# ============================================================
# INVALIDATION DES CACHES
# ============================================================


def clear_model_caches() -> None:
    """
    Vide les caches de modèles.

    Utile :
    - après une promotion MLflow ;
    - dans les tests ;
    - lors d'un changement de configuration.

    En production, un redémarrage des
    processus Django/Celery produit
    également cet effet.
    """

    load_local_model_bundle.cache_clear()
    load_mlflow_model.cache_clear()