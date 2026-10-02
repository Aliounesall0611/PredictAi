from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from .exceptions import MLEngineError
from .explainability import (
    FEATURE_DESCRIPTIONS,
    FEATURE_LABELS,
    _find_original_feature,
    _get_pipeline_parts,
    _to_dense,
    load_shap_explainer,
)
from .features import (
    ENGINEERED_COLUMNS,
    MODEL_INPUT_COLUMNS,
    prepare_features,
)


# ============================================================
# CONFIGURATION
# ============================================================


DEFAULT_SAMPLE_SIZE = 1000
DEFAULT_TOP_N = 10
DEFAULT_RANDOM_STATE = 42


# ============================================================
# VALIDATION
# ============================================================


def _validate_global_inputs(
    dataframe: pd.DataFrame,
    *,
    sample_size: int,
    top_n: int,
    random_state: int,
) -> None:
    """
    Valide les paramètres utilisés pour
    l'explicabilité SHAP globale.
    """

    # --------------------------------------------------------
    # DATAFRAME
    # --------------------------------------------------------

    if not isinstance(
        dataframe,
        pd.DataFrame,
    ):
        raise ValueError(
            "dataframe doit être un "
            "DataFrame pandas."
        )

    if dataframe.empty:
        raise ValueError(
            "Le jeu de données utilisé pour "
            "l'explication globale est vide."
        )

    # --------------------------------------------------------
    # SAMPLE SIZE
    # --------------------------------------------------------

    if not isinstance(
        sample_size,
        int,
    ):
        raise ValueError(
            "sample_size doit être "
            "un entier."
        )

    if sample_size < 1:
        raise ValueError(
            "sample_size doit être "
            "supérieur ou égal à 1."
        )

    # --------------------------------------------------------
    # TOP N
    # --------------------------------------------------------

    if not isinstance(
        top_n,
        int,
    ):
        raise ValueError(
            "top_n doit être un entier."
        )

    if top_n < 1:
        raise ValueError(
            "top_n doit être "
            "supérieur ou égal à 1."
        )

    # --------------------------------------------------------
    # RANDOM STATE
    # --------------------------------------------------------

    if not isinstance(
        random_state,
        int,
    ):
        raise ValueError(
            "random_state doit être "
            "un entier."
        )

    # --------------------------------------------------------
    # COLONNES OBLIGATOIRES
    # --------------------------------------------------------

    missing_columns = [
        column
        for column
        in MODEL_INPUT_COLUMNS
        if column
        not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            "Colonnes obligatoires "
            "manquantes pour "
            "l'explication globale : "
            + ", ".join(
                missing_columns
            )
        )


# ============================================================
# ÉCHANTILLONNAGE
# ============================================================


def _sample_reference_data(
    dataframe: pd.DataFrame,
    *,
    sample_size: int,
    random_state: int,
) -> pd.DataFrame:
    """
    Construit l'échantillon de référence.

    Si sample_size dépasse le nombre de lignes,
    toutes les lignes disponibles sont utilisées.
    """

    actual_sample_size = min(
        sample_size,
        len(dataframe),
    )

    # --------------------------------------------------------
    # TOUT LE DATASET
    # --------------------------------------------------------

    if (
        actual_sample_size
        == len(dataframe)
    ):
        return (
            dataframe[
                MODEL_INPUT_COLUMNS
            ]
            .copy()
            .reset_index(
                drop=True
            )
        )

    # --------------------------------------------------------
    # ÉCHANTILLON DÉTERMINISTE
    # --------------------------------------------------------

    return (
        dataframe[
            MODEL_INPUT_COLUMNS
        ]
        .sample(
            n=actual_sample_size,
            random_state=random_state,
        )
        .reset_index(
            drop=True
        )
    )


# ============================================================
# EXTRACTION DES VALEURS SHAP
# ============================================================


def _extract_global_shap_matrix(
    explanation,
    *,
    sample_count: int,
    feature_count: int,
) -> np.ndarray:
    """
    Extrait une matrice SHAP 2D :

        (clients, features techniques)

    pour la classe positive Churn.

    SHAP peut retourner plusieurs formats
    suivant la version ou le type du modèle.
    """

    values = np.asarray(
        explanation.values,
        dtype=float,
    )

    # --------------------------------------------------------
    # UNE SEULE LIGNE
    #
    # (features,)
    # --------------------------------------------------------

    if values.ndim == 1:
        if sample_count != 1:
            raise MLEngineError(
                "Format SHAP incompatible "
                "avec le nombre de clients."
            )

        matrix = values.reshape(
            1,
            -1,
        )

    # --------------------------------------------------------
    # FORMAT STANDARD
    #
    # (samples, features)
    # --------------------------------------------------------

    elif values.ndim == 2:
        matrix = values

    # --------------------------------------------------------
    # FORMAT MULTI-OUTPUT
    #
    # format habituel :
    # (samples, features, classes)
    #
    # format alternatif possible :
    # (samples, classes, features)
    # --------------------------------------------------------

    elif values.ndim == 3:

        # ----------------------------------------------------
        # samples × features × classes
        # ----------------------------------------------------

        if (
            values.shape[0]
            == sample_count
            and values.shape[1]
            == feature_count
        ):
            class_index = (
                1
                if values.shape[2] > 1
                else 0
            )

            matrix = values[
                :,
                :,
                class_index,
            ]

        # ----------------------------------------------------
        # samples × classes × features
        # ----------------------------------------------------

        elif (
            values.shape[0]
            == sample_count
            and values.shape[2]
            == feature_count
        ):
            class_index = (
                1
                if values.shape[1] > 1
                else 0
            )

            matrix = values[
                :,
                class_index,
                :,
            ]

        else:
            raise MLEngineError(
                "Format des valeurs SHAP "
                "globales non reconnu."
            )

    else:
        raise MLEngineError(
            "Dimensions des valeurs SHAP "
            "globales non reconnues."
        )

    # --------------------------------------------------------
    # CONVERSION FINALE
    # --------------------------------------------------------

    matrix = np.asarray(
        matrix,
        dtype=float,
    )

    # --------------------------------------------------------
    # CONTRÔLE NOMBRE DE CLIENTS
    # --------------------------------------------------------

    if (
        matrix.shape[0]
        != sample_count
    ):
        raise MLEngineError(
            "Le nombre de lignes SHAP ne "
            "correspond pas au nombre "
            "de clients analysés."
        )

    # --------------------------------------------------------
    # CONTRÔLE NOMBRE DE FEATURES
    # --------------------------------------------------------

    if (
        matrix.shape[1]
        != feature_count
    ):
        raise MLEngineError(
            "Le nombre de valeurs SHAP ne "
            "correspond pas au nombre de "
            "variables transformées."
        )

    return matrix


# ============================================================
# AGRÉGATION SHAP MÉTIER
# ============================================================


def _aggregate_business_shap(
    technical_values,
) -> tuple[
    float,
    float,
]:
    """
    Agrège les contributions SHAP techniques
    appartenant à une même variable métier.

    Une variable métier peut correspondre à
    plusieurs colonnes techniques, notamment
    après OneHotEncoder.

    Exemple :

        Contract
            ↓
        Contract_Month-to-month
        Contract_One year
        Contract_Two year

    Pour chaque client :

    1. on somme les contributions SHAP
       SIGNÉES des colonnes techniques ;

    2. on prend la valeur absolue de cette
       contribution métier regroupée ;

    3. on calcule la moyenne sur les clients.

    Formule correcte :

        mean(abs(sum(SHAP)))

    et NON :

        mean(sum(abs(SHAP)))

    Exemple :

        +2 et -1

    donne :

        abs(+2 + -1) = 1

    et non :

        abs(+2) + abs(-1) = 3
    """

    technical_values = np.asarray(
        technical_values,
        dtype=float,
    )

    if technical_values.ndim != 2:
        raise ValueError(
            "technical_values doit être "
            "une matrice 2D."
        )

    if (
        technical_values.shape[0]
        < 1
    ):
        raise ValueError(
            "technical_values doit contenir "
            "au moins un client."
        )

    # --------------------------------------------------------
    # SOMME SIGNÉE PAR CLIENT
    # --------------------------------------------------------

    per_customer_signed = np.sum(
        technical_values,
        axis=1,
    )

    # --------------------------------------------------------
    # VALEUR ABSOLUE APRÈS REGROUPEMENT
    # --------------------------------------------------------

    per_customer_absolute = np.abs(
        per_customer_signed
    )

    # --------------------------------------------------------
    # IMPORTANCE GLOBALE
    # --------------------------------------------------------

    mean_absolute_shap = float(
        np.mean(
            per_customer_absolute
        )
    )

    # --------------------------------------------------------
    # CONTRIBUTION SIGNÉE MOYENNE
    #
    # Information technique conservée dans
    # l'artefact mais NON utilisée pour déduire
    # une "direction globale" utilisateur.
    # --------------------------------------------------------

    mean_signed_shap = float(
        np.mean(
            per_customer_signed
        )
    )

    return (
        mean_absolute_shap,
        mean_signed_shap,
    )


# ============================================================
# MAPPING
# 53 FEATURES TECHNIQUES → 22 VARIABLES MÉTIER
# ============================================================


def _build_business_feature_indexes(
    transformed_feature_names: list[str],
    business_features: list[str],
) -> dict[
    str,
    list[int],
]:
    """
    Associe chaque variable métier aux indices
    des colonnes techniques qui lui appartiennent.
    """

    feature_indexes = {
        feature: []
        for feature
        in business_features
    }

    for (
        index,
        transformed_name,
    ) in enumerate(
        transformed_feature_names
    ):
        original_feature = (
            _find_original_feature(
                transformed_name,
                business_features,
            )
        )

        if original_feature is None:
            raise MLEngineError(
                "Impossible de rattacher "
                "la variable transformée "
                f"'{transformed_name}' "
                "à une variable métier."
            )

        feature_indexes[
            original_feature
        ].append(
            index
        )

    return feature_indexes


# ============================================================
# CALCUL DES IMPORTANCES MÉTIER
# ============================================================


def _build_business_importances(
    *,
    shap_matrix: np.ndarray,
    transformed_feature_names: list[str],
    business_features: list[str],
) -> list[
    dict[str, Any]
]:
    """
    Calcule l'importance SHAP globale pour
    chacune des 22 variables métier.
    """

    feature_indexes = (
        _build_business_feature_indexes(
            transformed_feature_names,
            business_features,
        )
    )

    raw_features = []

    # ========================================================
    # AGRÉGATION PAR VARIABLE MÉTIER
    # ========================================================

    for feature in business_features:

        indexes = feature_indexes.get(
            feature,
            [],
        )

        # ----------------------------------------------------
        # AUCUNE COLONNE TECHNIQUE
        # ----------------------------------------------------

        if not indexes:
            mean_absolute_shap = 0.0
            mean_signed_shap = 0.0

        # ----------------------------------------------------
        # UNE OU PLUSIEURS COLONNES TECHNIQUES
        # ----------------------------------------------------

        else:
            technical_values = (
                shap_matrix[
                    :,
                    indexes,
                ]
            )

            (
                mean_absolute_shap,
                mean_signed_shap,
            ) = _aggregate_business_shap(
                technical_values
            )

        raw_features.append(
            {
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
                "mean_absolute_shap_raw": (
                    mean_absolute_shap
                ),
                "mean_signed_shap_raw": (
                    mean_signed_shap
                ),
                "technical_feature_count": (
                    len(indexes)
                ),
                "is_engineered": (
                    feature
                    in ENGINEERED_COLUMNS
                ),
            }
        )

    # ========================================================
    # IMPORTANCE TOTALE
    # ========================================================

    total_global_importance = sum(
        item[
            "mean_absolute_shap_raw"
        ]
        for item
        in raw_features
    )

    # ========================================================
    # POURCENTAGES RELATIFS
    # ========================================================

    features_result = []

    for item in raw_features:

        mean_absolute_shap = (
            item[
                "mean_absolute_shap_raw"
            ]
        )

        if (
            total_global_importance
            > 0
        ):
            relative_importance = (
                mean_absolute_shap
                / total_global_importance
                * 100
            )

        else:
            relative_importance = 0.0

        features_result.append(
            {
                "feature": (
                    item["feature"]
                ),
                "label": (
                    item["label"]
                ),
                "description": (
                    item["description"]
                ),
                "mean_absolute_shap": (
                    round(
                        mean_absolute_shap,
                        6,
                    )
                ),
                "mean_signed_shap": (
                    round(
                        item[
                            "mean_signed_shap_raw"
                        ],
                        6,
                    )
                ),
                "relative_importance_percent": (
                    round(
                        relative_importance,
                        2,
                    )
                ),
                "technical_feature_count": (
                    item[
                        "technical_feature_count"
                    ]
                ),
                "is_engineered": (
                    item[
                        "is_engineered"
                    ]
                ),
                # Valeur utilisée uniquement
                # pendant le tri.
                "_sort_value": (
                    mean_absolute_shap
                ),
            }
        )

    # ========================================================
    # TRI
    # ========================================================

    features_result.sort(
        key=lambda item: (
            item[
                "_sort_value"
            ]
        ),
        reverse=True,
    )

    # ========================================================
    # RANGS
    # ========================================================

    for rank, item in enumerate(
        features_result,
        start=1,
    ):
        item["rank"] = rank

        # Champ temporaire non exposé.
        item.pop(
            "_sort_value",
            None,
        )

    return features_result


# ============================================================
# FONCTION PUBLIQUE
# ============================================================


def explain_global_churn(
    dataframe: pd.DataFrame,
    *,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    top_n: int = DEFAULT_TOP_N,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> dict[str, Any]:
    """
    Produit une explication SHAP globale
    du modèle de churn PredictAI.

    Le calcul suit exactement la même chaîne
    de préparation que la prédiction :

        données brutes
            ↓
        prepare_features()
            ↓
        ColumnTransformer
            ↓
        modèle XGBoost
            ↓
        TreeExplainer
            ↓
        53 features techniques
            ↓
        22 variables métier

    L'importance d'une variable métier est :

        mean(abs(sum(SHAP)))

    La somme signée est effectuée AVANT la
    valeur absolue afin de respecter le même
    regroupement que l'explication locale.
    """

    # ========================================================
    # VALIDATION
    # ========================================================

    _validate_global_inputs(
        dataframe,
        sample_size=sample_size,
        top_n=top_n,
        random_state=random_state,
    )

    source_row_count = len(
        dataframe
    )

    # ========================================================
    # ÉCHANTILLON
    # ========================================================

    sampled_dataframe = (
        _sample_reference_data(
            dataframe,
            sample_size=sample_size,
            random_state=random_state,
        )
    )

    actual_sample_size = len(
        sampled_dataframe
    )

    # ========================================================
    # FEATURE ENGINEERING
    # ========================================================

    try:
        features = prepare_features(
            sampled_dataframe
        )

    except Exception as exc:
        raise MLEngineError(
            "Impossible de préparer le jeu "
            "de données pour l'explication "
            "SHAP globale."
        ) from exc

    business_features = list(
        features.columns
    )

    business_feature_count = len(
        business_features
    )

    # ========================================================
    # PIPELINE
    # ========================================================

    (
        bundle,
        pipeline,
        preprocessor,
        estimator,
    ) = _get_pipeline_parts()

    # `pipeline` est volontairement conservé
    # ici : cela confirme que l'explication
    # travaille avec le même bundle que
    # le moteur de prédiction.
    _ = pipeline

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
            "Impossible de transformer "
            "l'échantillon pour "
            "l'explication SHAP globale."
        ) from exc

    transformed = _to_dense(
        transformed
    )

    transformed = np.asarray(
        transformed,
        dtype=float,
    )

    # ========================================================
    # NOMS DES FEATURES TECHNIQUES
    # ========================================================

    try:
        transformed_feature_names = list(
            preprocessor
            .get_feature_names_out()
        )

    except Exception as exc:
        raise MLEngineError(
            "Impossible de récupérer les noms "
            "des variables transformées."
        ) from exc

    transformed_feature_count = len(
        transformed_feature_names
    )

    # ========================================================
    # CONTRÔLES DE COHÉRENCE
    # ========================================================

    if transformed.ndim != 2:
        raise MLEngineError(
            "Le préprocesseur doit produire "
            "une matrice 2D."
        )

    if (
        transformed.shape[0]
        != actual_sample_size
    ):
        raise MLEngineError(
            "Le nombre de clients transformés "
            "ne correspond pas à "
            "l'échantillon de référence."
        )

    if (
        transformed.shape[1]
        != transformed_feature_count
    ):
        raise MLEngineError(
            "Le nombre de colonnes transformées "
            "ne correspond pas aux noms "
            "de variables produits."
        )

    expected_feature_count = getattr(
        estimator,
        "n_features_in_",
        transformed_feature_count,
    )

    if (
        int(
            expected_feature_count
        )
        != transformed_feature_count
    ):
        raise MLEngineError(
            "Le nombre de variables produit "
            "par le préprocesseur ne correspond "
            "pas au modèle XGBoost."
        )

    # ========================================================
    # SHAP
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
            "l'explication SHAP globale."
        ) from exc

    shap_matrix = (
        _extract_global_shap_matrix(
            explanation,
            sample_count=(
                actual_sample_size
            ),
            feature_count=(
                transformed_feature_count
            ),
        )
    )

    # ========================================================
    # 53 → 22
    # ========================================================

    features_result = (
        _build_business_importances(
            shap_matrix=shap_matrix,
            transformed_feature_names=(
                transformed_feature_names
            ),
            business_features=(
                business_features
            ),
        )
    )

    # ========================================================
    # TOP N
    # ========================================================

    effective_top_n = min(
        top_n,
        len(
            features_result
        ),
    )

    top_features = (
        features_result[
            :effective_top_n
        ]
    )

    # ========================================================
    # MÉTADONNÉES
    # ========================================================

    generated_at = (
        datetime.now(
            timezone.utc
        )
        .isoformat()
    )

    # ========================================================
    # RÉSULTAT JSON-SAFE
    # ========================================================

    return {
        "schema_version": 1,
        "method": (
            "SHAP TreeExplainer"
        ),
        "aggregation_method": (
            "mean(abs(sum(SHAP))) "
            "par variable métier"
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
        "generated_at": (
            generated_at
        ),
        # ----------------------------------------------------
        # DATASET DE RÉFÉRENCE
        # ----------------------------------------------------
        "source_rows": int(
            source_row_count
        ),
        "source_row_count": int(
            source_row_count
        ),
        # ----------------------------------------------------
        # ÉCHANTILLON
        # ----------------------------------------------------
        "sample_size": int(
            actual_sample_size
        ),
        "sampled_rows": int(
            actual_sample_size
        ),
        "requested_sample_size": int(
            sample_size
        ),
        "random_state": int(
            random_state
        ),
        # ----------------------------------------------------
        # FEATURES
        # ----------------------------------------------------
        "feature_count": int(
            business_feature_count
        ),
        "business_feature_count": int(
            business_feature_count
        ),
        "transformed_feature_count": int(
            transformed_feature_count
        ),
        "top_n": int(
            effective_top_n
        ),
        # ----------------------------------------------------
        # RÉSULTATS
        # ----------------------------------------------------
        #
        # `features` contient les 22 variables
        # afin que l'importance relative soit
        # interprétable sur tout le modèle.
        #
        # `top_features` sert à l'affichage.
        # ----------------------------------------------------
        "features": (
            features_result
        ),
        "top_features": (
            top_features
        ),
        # ----------------------------------------------------
        # SÉMANTIQUE
        # ----------------------------------------------------
        "interpretation": (
            "L'importance relative représente "
            "le poids global de chaque variable "
            "dans les explications SHAP de "
            "l'échantillon de référence. "
            "Elle ne correspond pas à une "
            "variation en points de probabilité "
            "et ne démontre pas une relation "
            "de cause à effet."
        ),
    }


# ============================================================
# ALIAS DE COMPATIBILITÉ
# ============================================================
#
# Ils évitent de casser un ancien script qui
# importerait un autre nom de fonction.
#
# La fonction canonique reste :
#
#     explain_global_churn()
#
# ============================================================


def explain_global_dataset(
    dataframe: pd.DataFrame,
    *,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    top_n: int = DEFAULT_TOP_N,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> dict[str, Any]:
    return explain_global_churn(
        dataframe,
        sample_size=sample_size,
        top_n=top_n,
        random_state=random_state,
    )


def build_global_explanation(
    dataframe: pd.DataFrame,
    *,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    top_n: int = DEFAULT_TOP_N,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> dict[str, Any]:
    return explain_global_churn(
        dataframe,
        sample_size=sample_size,
        top_n=top_n,
        random_state=random_state,
    )


def generate_global_explanation(
    dataframe: pd.DataFrame,
    *,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    top_n: int = DEFAULT_TOP_N,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> dict[str, Any]:
    return explain_global_churn(
        dataframe,
        sample_size=sample_size,
        top_n=top_n,
        random_state=random_state,
    )


def compute_global_explanation(
    dataframe: pd.DataFrame,
    *,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    top_n: int = DEFAULT_TOP_N,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> dict[str, Any]:
    return explain_global_churn(
        dataframe,
        sample_size=sample_size,
        top_n=top_n,
        random_state=random_state,
    )


def generate_global_shap_explanation(
    dataframe: pd.DataFrame,
    *,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    top_n: int = DEFAULT_TOP_N,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> dict[str, Any]:
    return explain_global_churn(
        dataframe,
        sample_size=sample_size,
        top_n=top_n,
        random_state=random_state,
    )