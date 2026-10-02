from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd
import shap

from .exceptions import (
    InvalidPredictionInputError,
    MLEngineError,
)
from .features import (
    ENGINEERED_COLUMNS,
    FINAL_MODEL_COLUMNS,
    prepare_features,
)
from .services import load_model_bundle


# ============================================================
# LIBELLÉS MÉTIER
# ============================================================


FEATURE_LABELS = {
    "gender": "Genre",
    "SeniorCitizen": "Client senior",
    "Partner": "Vie en couple",
    "Dependents": "Personnes à charge",
    "tenure": "Ancienneté du client",
    "PhoneService": "Service téléphonique",
    "MultipleLines": "Lignes téléphoniques multiples",
    "InternetService": "Type de service Internet",
    "OnlineSecurity": "Sécurité en ligne",
    "OnlineBackup": "Sauvegarde en ligne",
    "DeviceProtection": "Protection des appareils",
    "TechSupport": "Support technique",
    "StreamingTV": "Service de télévision en streaming",
    "StreamingMovies": "Service de films en streaming",
    "Contract": "Type de contrat",
    "PaperlessBilling": "Facturation électronique",
    "PaymentMethod": "Mode de paiement",
    "MonthlyCharges": "Frais mensuels",
    "TotalCharges": "Montant total facturé",
    "TenureGroup": "Tranche d'ancienneté",
    "TotalServices": "Nombre de services actifs",
    "AutomaticPayment": "Paiement automatique",
}


# ============================================================
# DESCRIPTIONS MÉTIER
# ============================================================


FEATURE_DESCRIPTIONS = {
    "gender": (
        "Genre renseigné pour le client."
    ),
    "SeniorCitizen": (
        "Indique si le client appartient "
        "à la catégorie senior."
    ),
    "Partner": (
        "Indique si le client vit avec "
        "un partenaire."
    ),
    "Dependents": (
        "Indique si le client a des "
        "personnes à charge."
    ),
    "tenure": (
        "Nombre de mois depuis le début "
        "de la relation avec le client."
    ),
    "PhoneService": (
        "Indique si le client dispose "
        "d'un service téléphonique."
    ),
    "MultipleLines": (
        "Indique si plusieurs lignes "
        "téléphoniques sont utilisées."
    ),
    "InternetService": (
        "Technologie de connexion Internet "
        "utilisée par le client."
    ),
    "OnlineSecurity": (
        "Présence ou absence d'un service "
        "de sécurité en ligne."
    ),
    "OnlineBackup": (
        "Présence ou absence d'un service "
        "de sauvegarde en ligne."
    ),
    "DeviceProtection": (
        "Présence ou absence d'une protection "
        "des appareils."
    ),
    "TechSupport": (
        "Présence ou absence d'un service "
        "de support technique."
    ),
    "StreamingTV": (
        "Utilisation du service de télévision "
        "en streaming."
    ),
    "StreamingMovies": (
        "Utilisation du service de films "
        "en streaming."
    ),
    "Contract": (
        "Durée d'engagement du contrat "
        "du client."
    ),
    "PaperlessBilling": (
        "Indique si la facturation est "
        "dématérialisée."
    ),
    "PaymentMethod": (
        "Méthode utilisée par le client "
        "pour régler ses factures."
    ),
    "MonthlyCharges": (
        "Montant facturé chaque mois "
        "au client."
    ),
    "TotalCharges": (
        "Montant total facturé depuis "
        "le début de la relation client."
    ),
    "TenureGroup": (
        "Tranche d'ancienneté calculée à "
        "partir du nombre de mois."
    ),
    "TotalServices": (
        "Nombre total de services actifs "
        "utilisés par le client."
    ),
    "AutomaticPayment": (
        "Indique si le client utilise "
        "un moyen de paiement automatique."
    ),
}


# ============================================================
# TRADUCTION DES VALEURS
# ============================================================


VALUE_TRANSLATIONS = {
    "Female": "Femme",
    "Male": "Homme",

    "Yes": "Oui",
    "No": "Non",

    "No phone service": (
        "Aucun service téléphonique"
    ),

    "DSL": "DSL",
    "Fiber optic": "Fibre optique",

    "No internet service": (
        "Aucun service Internet"
    ),

    "Month-to-month": "Mensuel",
    "One year": "Un an",
    "Two year": "Deux ans",

    "Bank transfer (automatic)": (
        "Virement bancaire automatique"
    ),

    "Credit card (automatic)": (
        "Carte bancaire automatique"
    ),

    "Electronic check": (
        "Chèque électronique"
    ),

    "Mailed check": (
        "Chèque envoyé par courrier"
    ),

    "0-6 months": "0 à 6 mois",
    "7-12 months": "7 à 12 mois",
    "13-24 months": "13 à 24 mois",
    "25-48 months": "25 à 48 mois",
    "49-72 months": "49 à 72 mois",
}


# ============================================================
# CONSTANTES
# ============================================================


DIRECTION_INCREASE = "increase"
DIRECTION_DECREASE = "decrease"
DIRECTION_NEUTRAL = "neutral"


IMPORTANCE_HIGH = "high"
IMPORTANCE_MEDIUM = "medium"
IMPORTANCE_LOW = "low"


# ============================================================
# EXPLAINER SHAP
# ============================================================


@lru_cache(maxsize=1)
def load_shap_explainer():
    """
    Charge et met en cache TreeExplainer.

    Le modèle XGBoost est lui-même déjà
    chargé en cache par load_model_bundle().
    """

    bundle = load_model_bundle()

    pipeline = bundle["model"]

    try:
        estimator = (
            pipeline.named_steps[
                "model"
            ]
        )

    except (
        AttributeError,
        KeyError,
    ) as exc:
        raise MLEngineError(
            "Le modèle chargé ne possède pas "
            "l'étape 'model' nécessaire "
            "à l'explicabilité SHAP."
        ) from exc

    try:
        return shap.TreeExplainer(
            estimator
        )

    except Exception as exc:
        raise MLEngineError(
            "Impossible d'initialiser "
            "le moteur d'explicabilité SHAP."
        ) from exc


# ============================================================
# OUTILS INTERNES
# ============================================================


def _get_pipeline_parts():
    """
    Retourne le pipeline, le preprocessor
    et le modèle final XGBoost.
    """

    bundle = load_model_bundle()

    pipeline = bundle["model"]

    try:
        preprocessor = (
            pipeline.named_steps[
                "preprocessor"
            ]
        )

        estimator = (
            pipeline.named_steps[
                "model"
            ]
        )

    except (
        AttributeError,
        KeyError,
    ) as exc:
        raise MLEngineError(
            "Structure du pipeline ML "
            "incompatible avec SHAP."
        ) from exc

    return (
        bundle,
        pipeline,
        preprocessor,
        estimator,
    )


def _find_original_feature(
    transformed_name: str,
    original_features: list[str],
) -> str | None:
    """
    Retrouve la variable métier à partir
    du nom produit par ColumnTransformer.

    Exemple :

    categorical__Contract_Month-to-month

    devient :

    Contract
    """

    clean_name = (
        transformed_name.split(
            "__",
            1,
        )[-1]
    )

    # --------------------------------------------------------
    # FEATURE NUMÉRIQUE
    # --------------------------------------------------------

    if clean_name in original_features:
        return clean_name

    # --------------------------------------------------------
    # FEATURE ONE-HOT ENCODÉE
    # --------------------------------------------------------

    ordered_features = sorted(
        original_features,
        key=len,
        reverse=True,
    )

    for feature in ordered_features:
        prefix = (
            f"{feature}_"
        )

        if clean_name.startswith(
            prefix
        ):
            return feature

    return None


def _to_dense(
    matrix,
):
    """
    Convertit éventuellement une matrice
    sparse en tableau NumPy dense.

    Pour une seule ligne et seulement
    53 colonnes, le coût mémoire est
    négligeable.
    """

    if hasattr(
        matrix,
        "toarray",
    ):
        return matrix.toarray()

    return np.asarray(
        matrix
    )


def _extract_shap_values(
    explanation,
    feature_count: int,
) -> np.ndarray:
    """
    Récupère les valeurs SHAP correspondant
    à la classe positive : Churn.
    """

    values = np.asarray(
        explanation.values
    )

    # --------------------------------------------------------
    # FORMAT :
    # (features,)
    # --------------------------------------------------------

    if values.ndim == 1:
        result = values

    # --------------------------------------------------------
    # FORMAT HABITUEL BINAIRE :
    # (samples, features)
    # --------------------------------------------------------

    elif values.ndim == 2:
        result = values[0]

    # --------------------------------------------------------
    # FORMAT MULTI-OUTPUT :
    # (samples, features, classes)
    # --------------------------------------------------------

    elif values.ndim == 3:
        if (
            values.shape[1]
            == feature_count
        ):
            class_index = (
                1
                if values.shape[2] > 1
                else 0
            )

            result = (
                values[
                    0,
                    :,
                    class_index,
                ]
            )

        else:
            raise MLEngineError(
                "Format des valeurs SHAP "
                "non reconnu."
            )

    else:
        raise MLEngineError(
            "Dimensions des valeurs SHAP "
            "non reconnues."
        )

    result = np.asarray(
        result,
        dtype=float,
    )

    if (
        result.shape[0]
        != feature_count
    ):
        raise MLEngineError(
            "Le nombre de valeurs SHAP ne "
            "correspond pas au nombre "
            "de variables du modèle."
        )

    return result


def _extract_base_value(
    explanation,
) -> float:
    """
    Extrait la valeur de référence SHAP
    pour la classe positive.
    """

    base_values = np.asarray(
        explanation.base_values
    )

    if base_values.ndim == 0:
        return float(
            base_values
        )

    if base_values.ndim == 1:
        if base_values.size == 1:
            return float(
                base_values[0]
            )

        return float(
            base_values[-1]
        )

    # Cas :
    # (samples, classes)
    if base_values.ndim >= 2:
        first_sample = np.asarray(
            base_values[0]
        ).reshape(
            -1
        )

        return float(
            first_sample[-1]
        )

    raise MLEngineError(
        "Impossible de lire la valeur "
        "de référence SHAP."
    )


def _to_python_value(
    value,
):
    """
    Convertit les types pandas / NumPy
    en valeurs sérialisables en JSON.
    """

    if value is None:
        return None

    try:
        if pd.isna(
            value
        ):
            return None

    except (
        TypeError,
        ValueError,
    ):
        pass

    if isinstance(
        value,
        np.generic,
    ):
        return value.item()

    # pandas.Categorical peut produire
    # différents types scalaires.
    if not isinstance(
        value,
        (
            str,
            int,
            float,
            bool,
        ),
    ):
        return str(
            value
        )

    return value


def _format_feature_value(
    feature: str,
    raw_value,
) -> str:
    """
    Traduit les valeurs techniques
    en texte compréhensible.
    """

    value = _to_python_value(
        raw_value
    )

    if value is None:
        return "Non renseigné"

    # --------------------------------------------------------
    # ANCIENNETÉ
    # --------------------------------------------------------

    if feature == "tenure":
        months = int(
            float(
                value
            )
        )

        return (
            f"{months} mois"
        )

    # --------------------------------------------------------
    # MONTANTS
    # --------------------------------------------------------

    if feature in {
        "MonthlyCharges",
        "TotalCharges",
    }:
        number = float(
            value
        )

        formatted = (
            f"{number:,.2f}"
            .replace(
                ",",
                " ",
            )
            .replace(
                ".",
                ",",
            )
        )

        return formatted

    # --------------------------------------------------------
    # TOTAL SERVICES
    # --------------------------------------------------------

    if feature == "TotalServices":
        number = int(
            float(
                value
            )
        )

        suffix = (
            "service"
            if number <= 1
            else "services"
        )

        return (
            f"{number} {suffix}"
        )

    # --------------------------------------------------------
    # PAIEMENT AUTOMATIQUE
    # --------------------------------------------------------

    if feature == "AutomaticPayment":
        return (
            "Oui"
            if int(
                float(
                    value
                )
            )
            == 1
            else "Non"
        )

    # --------------------------------------------------------
    # TRADUCTIONS GÉNÉRALES
    # --------------------------------------------------------

    translated = (
        VALUE_TRANSLATIONS.get(
            str(
                value
            )
        )
    )

    if translated is not None:
        return translated

    return str(
        value
    )


def _get_direction(
    shap_value: float,
) -> tuple[str, str]:
    """
    Une valeur SHAP positive pousse
    le modèle vers davantage de churn.

    Une valeur négative pousse le modèle
    vers moins de churn.
    """

    epsilon = 1e-12

    if shap_value > epsilon:
        return (
            DIRECTION_INCREASE,
            "Augmente le risque",
        )

    if shap_value < -epsilon:
        return (
            DIRECTION_DECREASE,
            "Réduit le risque",
        )

    return (
        DIRECTION_NEUTRAL,
        "Influence neutre",
    )


def _get_importance(
    share_percent: float,
) -> tuple[str, str]:
    """
    Importance relative au sein de CETTE
    prédiction.

    Il ne s'agit pas d'une importance
    globale du modèle.
    """

    if share_percent >= 25:
        return (
            IMPORTANCE_HIGH,
            "Influence forte",
        )

    if share_percent >= 10:
        return (
            IMPORTANCE_MEDIUM,
            "Influence modérée",
        )

    return (
        IMPORTANCE_LOW,
        "Influence faible",
    )


def _sigmoid(
    value: float,
) -> float:
    """
    Transformation stable d'une marge
    XGBoost vers une probabilité.
    """

    if value >= 0:
        return (
            1.0
            / (
                1.0
                + math.exp(
                    -value
                )
            )
        )

    exp_value = math.exp(
        value
    )

    return (
        exp_value
        / (
            1.0
            + exp_value
        )
    )


# ============================================================
# EXPLICATION PRINCIPALE
# ============================================================


def explain_churn_prediction(
    customer_data: dict[str, Any],
    *,
    top_n: int = 5,
) -> dict[str, Any]:
    """
    Explique localement une prédiction
    de churn grâce à SHAP.

    La fonction :

    1. applique exactement le même feature
       engineering que predict_churn();

    2. exécute le même ColumnTransformer;

    3. calcule les valeurs SHAP du modèle
       XGBoost;

    4. regroupe les 53 features techniques
       en 22 variables métier;

    5. produit des facteurs compréhensibles
       pour un utilisateur non technique.
    """

    # ========================================================
    # VALIDATION
    # ========================================================

    if not isinstance(
        customer_data,
        dict,
    ):
        raise InvalidPredictionInputError(
            "customer_data doit être "
            "un dictionnaire Python."
        )

    if not isinstance(
        top_n,
        int,
    ):
        raise InvalidPredictionInputError(
            "top_n doit être "
            "un entier."
        )

    if top_n < 1:
        raise InvalidPredictionInputError(
            "top_n doit être "
            "supérieur ou égal à 1."
        )

    top_n = min(
        top_n,
        len(
            FINAL_MODEL_COLUMNS
        ),
    )

    # ========================================================
    # MÊME FEATURE ENGINEERING
    # QUE POUR LA PRÉDICTION
    # ========================================================

    dataframe = pd.DataFrame(
        [
            customer_data
        ]
    )

    features = prepare_features(
        dataframe
    )

    (
        bundle,
        pipeline,
        preprocessor,
        estimator,
    ) = _get_pipeline_parts()

    # ========================================================
    # PREPROCESSING
    # ========================================================

    try:
        transformed = (
            preprocessor.transform(
                features
            )
        )

    except Exception as exc:
        raise MLEngineError(
            "Impossible de préparer les "
            "données pour l'explication SHAP."
        ) from exc

    transformed = _to_dense(
        transformed
    )

    transformed_feature_names = list(
        preprocessor
        .get_feature_names_out()
    )

    transformed_feature_count = len(
        transformed_feature_names
    )

    # ========================================================
    # CONTRÔLE DE COHÉRENCE
    # ========================================================

    expected_feature_count = getattr(
        estimator,
        "n_features_in_",
        transformed_feature_count,
    )

    if (
        transformed_feature_count
        != expected_feature_count
    ):
        raise MLEngineError(
            "Le nombre de variables produites "
            "par le préprocesseur ne correspond "
            "pas au modèle XGBoost."
        )

    # ========================================================
    # CALCUL SHAP
    # ========================================================

    explainer = (
        load_shap_explainer()
    )

    try:
        explanation = explainer(
            transformed,
            check_additivity=False,
        )

    except Exception as exc:
        raise MLEngineError(
            "Impossible de calculer "
            "l'explication SHAP."
        ) from exc

    shap_values = (
        _extract_shap_values(
            explanation,
            transformed_feature_count,
        )
    )

    base_value = (
        _extract_base_value(
            explanation
        )
    )

    # ========================================================
    # 53 FEATURES
    # → 22 FEATURES MÉTIER
    # ========================================================

    original_features = list(
        features.columns
    )

    grouped_values = {
        feature: 0.0
        for feature
        in original_features
    }

    for (
        transformed_name,
        shap_value,
    ) in zip(
        transformed_feature_names,
        shap_values,
    ):
        original_feature = (
            _find_original_feature(
                transformed_name,
                original_features,
            )
        )

        if original_feature is None:
            raise MLEngineError(
                "Impossible de rattacher "
                "la variable transformée "
                f"'{transformed_name}' "
                "à une variable métier."
            )

        grouped_values[
            original_feature
        ] += float(
            shap_value
        )

    # ========================================================
    # IMPORTANCE RELATIVE
    # ========================================================

    total_absolute_contribution = sum(
        abs(
            value
        )
        for value
        in grouped_values.values()
    )

    feature_row = (
        features.iloc[0]
    )

    factors = []

    for feature in original_features:
        shap_value = float(
            grouped_values[
                feature
            ]
        )

        absolute_value = abs(
            shap_value
        )

        if (
            total_absolute_contribution
            > 0
        ):
            share_percent = (
                absolute_value
                / total_absolute_contribution
                * 100
            )

        else:
            share_percent = 0.0

        (
            direction,
            direction_label,
        ) = _get_direction(
            shap_value
        )

        (
            importance,
            importance_label,
        ) = _get_importance(
            share_percent
        )

        raw_value = (
            feature_row[
                feature
            ]
        )

        factor = {
            "feature": feature,

            "label": (
                FEATURE_LABELS.get(
                    feature,
                    feature,
                )
            ),

            "description": (
                FEATURE_DESCRIPTIONS.get(
                    feature,
                    "",
                )
            ),

            "raw_value": (
                _to_python_value(
                    raw_value
                )
            ),

            "value": (
                _format_feature_value(
                    feature,
                    raw_value,
                )
            ),

            "shap_value": round(
                shap_value,
                6,
            ),

            "absolute_shap_value": round(
                absolute_value,
                6,
            ),

            "contribution_share_percent": (
                round(
                    share_percent,
                    2,
                )
            ),

            "direction": direction,

            "direction_label": (
                direction_label
            ),

            "importance": importance,

            "importance_label": (
                importance_label
            ),

            "is_engineered": (
                feature
                in ENGINEERED_COLUMNS
            ),
        }

        factors.append(
            factor
        )

    # ========================================================
    # TRI PAR IMPORTANCE
    # ========================================================

    factors.sort(
        key=lambda factor: (
            factor[
                "absolute_shap_value"
            ]
        ),
        reverse=True,
    )

    top_factors = (
        factors[
            :top_n
        ]
    )

    # ========================================================
    # PROBABILITÉ RÉELLE DU PIPELINE
    # ========================================================

    try:
        probability = float(
            pipeline.predict_proba(
                features
            )[
                0,
                1,
            ]
        )

    except Exception as exc:
        raise MLEngineError(
            "Impossible de vérifier "
            "la probabilité du modèle."
        ) from exc

    threshold = float(
        bundle[
            "threshold"
        ]
    )

    prediction = int(
        probability
        >= threshold
    )

    # ========================================================
    # RECONSTRUCTION SHAP
    # ========================================================
    #
    # TreeExplainer explique ici la sortie
    # brute de XGBoost.
    #
    # Pour une classification logistique,
    # cette sortie brute peut être repassée
    # dans une sigmoïde pour retrouver
    # la probabilité.
    # ========================================================

    raw_model_output = (
        base_value
        + float(
            np.sum(
                shap_values
            )
        )
    )

    reconstructed_probability = (
        _sigmoid(
            raw_model_output
        )
    )

    # ========================================================
    # RÉSULTAT
    # ========================================================

    return {
        "method": (
            "SHAP TreeExplainer"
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

        "prediction": prediction,

        "prediction_label": (
            "Churn"
            if prediction == 1
            else "No Churn"
        ),

        "churn_probability": (
            probability
        ),

        "churn_probability_percent": (
            round(
                probability
                * 100,
                2,
            )
        ),

        "threshold": threshold,

        # Valeur technique.
        # Elle ne devra pas être affichée
        # directement à l'utilisateur final.
        "base_value": round(
            base_value,
            6,
        ),

        "raw_model_output": round(
            raw_model_output,
            6,
        ),

        "reconstructed_probability": (
            reconstructed_probability
        ),

        "reconstructed_probability_percent": (
            round(
                reconstructed_probability
                * 100,
                2,
            )
        ),

        "feature_count": len(
            original_features
        ),

        "transformed_feature_count": (
            transformed_feature_count
        ),

        "top_factors": (
            top_factors
        ),

        "factors": factors,
    }