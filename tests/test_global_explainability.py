import inspect
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from apps.ml_engine import global_explainability
from apps.ml_engine.explainability import (
    FEATURE_LABELS,
)
from apps.ml_engine.features import (
    MODEL_INPUT_COLUMNS,
)


# ============================================================
# CHEMIN DU DATASET DE RÉFÉRENCE
# ============================================================


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)


REFERENCE_DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "telco_churn_clean.csv"
)


# ============================================================
# RÉSOLUTION DE LA FONCTION GLOBALE
# ============================================================


def get_global_explanation_function():
    """
    Retourne la fonction publique utilisée
    pour générer l'explication SHAP globale.

    La petite résolution par nom permet de
    garder ce test compatible avec le nom
    actuellement utilisé dans le module.
    """

    candidate_names = (
        "explain_global_churn",
        "explain_global_dataset",
        "build_global_explanation",
        "generate_global_explanation",
        "compute_global_explanation",
    )

    for name in candidate_names:
        function = getattr(
            global_explainability,
            name,
            None,
        )

        if callable(function):
            return function

    # --------------------------------------------------------
    # DERNIER RECOURS
    # --------------------------------------------------------
    #
    # On cherche une fonction publique du module qui possède
    # les paramètres caractéristiques du moteur global.
    # --------------------------------------------------------

    for name, function in inspect.getmembers(
        global_explainability,
        inspect.isfunction,
    ):
        if name.startswith("_"):
            continue

        if (
            function.__module__
            != global_explainability.__name__
        ):
            continue

        signature = inspect.signature(
            function
        )

        parameter_names = set(
            signature.parameters
        )

        if {
            "sample_size",
            "top_n",
        }.issubset(
            parameter_names
        ):
            return function

    raise AssertionError(
        "Impossible de trouver la fonction "
        "publique d'explication SHAP globale "
        "dans apps.ml_engine.global_explainability."
    )


def run_global_explanation(
    dataframe,
    *,
    sample_size=25,
    top_n=22,
    random_state=42,
):
    """
    Exécute le moteur d'explication globale
    avec les arguments réellement acceptés
    par sa signature.
    """

    function = (
        get_global_explanation_function()
    )

    signature = inspect.signature(
        function
    )

    parameters = (
        signature.parameters
    )

    kwargs = {}

    if "sample_size" in parameters:
        kwargs[
            "sample_size"
        ] = sample_size

    if "top_n" in parameters:
        kwargs[
            "top_n"
        ] = top_n

    if "random_state" in parameters:
        kwargs[
            "random_state"
        ] = random_state

    return function(
        dataframe,
        **kwargs,
    )


# ============================================================
# OUTILS DE LECTURE DU RÉSULTAT
# ============================================================


def get_features(
    explanation,
):
    """
    Récupère la liste complète des variables
    métier du résultat global.
    """

    features = explanation.get(
        "features"
    )

    if isinstance(
        features,
        list,
    ):
        return features

    # Compatibilité avec une éventuelle
    # clé top_features.
    features = explanation.get(
        "top_features"
    )

    if isinstance(
        features,
        list,
    ):
        return features

    raise AssertionError(
        "Le résultat global ne contient "
        "aucune liste de variables métier."
    )


def get_used_sample_size(
    explanation,
):
    """
    Récupère le nombre réel de lignes utilisées
    dans l'échantillon, quelle que soit la clé
    de métadonnée employée par le module.
    """

    candidate_keys = (
        "sample_size",
        "sampled_rows",
        "sample_row_count",
        "used_sample_size",
    )

    for key in candidate_keys:
        value = explanation.get(
            key
        )

        if isinstance(
            value,
            (int, np.integer),
        ):
            return int(
                value
            )

    sample_metadata = explanation.get(
        "sample"
    )

    if isinstance(
        sample_metadata,
        dict,
    ):
        for key in (
            "size",
            "used_size",
            "sample_size",
            "rows",
        ):
            value = sample_metadata.get(
                key
            )

            if isinstance(
                value,
                (int, np.integer),
            ):
                return int(
                    value
                )

    raise AssertionError(
        "Impossible de déterminer la taille "
        "de l'échantillon dans les métadonnées."
    )


# ============================================================
# FIXTURE DATASET
# ============================================================


@pytest.fixture(scope="module")
def reference_dataframe():
    """
    Charge le dataset de référence utilisé
    pour l'explicabilité globale.

    Seules les 19 variables d'entrée attendues
    par PredictAI sont conservées.
    """

    assert (
        REFERENCE_DATASET_PATH.exists()
    ), (
        "Dataset de référence introuvable : "
        f"{REFERENCE_DATASET_PATH}"
    )

    dataframe = pd.read_csv(
        REFERENCE_DATASET_PATH
    )

    missing_columns = [
        column
        for column in MODEL_INPUT_COLUMNS
        if column
        not in dataframe.columns
    ]

    assert not missing_columns, (
        "Le dataset de référence ne contient "
        "pas toutes les variables requises : "
        f"{missing_columns}"
    )

    return dataframe[
        MODEL_INPUT_COLUMNS
    ].copy()


@pytest.fixture(scope="module")
def global_explanation(
    reference_dataframe,
):
    """
    Calcule une seule fois l'explication
    globale utilisée par les tests de lecture.

    Un petit échantillon suffit ici : on teste
    le contrat logiciel, pas la stabilité
    statistique du modèle.
    """

    sample_size = min(
        25,
        len(
            reference_dataframe
        ),
    )

    return run_global_explanation(
        reference_dataframe,
        sample_size=sample_size,
        top_n=22,
        random_state=42,
    )


# ============================================================
# 1. STRUCTURE DU RÉSULTAT
# ============================================================


def test_global_explanation_returns_expected_structure(
    global_explanation,
):
    assert isinstance(
        global_explanation,
        dict,
    )

    assert (
        global_explanation.get(
            "method"
        )
        == "SHAP TreeExplainer"
    )

    assert (
        global_explanation.get(
            "aggregation_method"
        )
        == (
            "mean(abs(sum(SHAP))) "
            "par variable métier"
        )
    )

    assert (
        "model_name"
        in global_explanation
    )

    assert (
        "model_version"
        in global_explanation
    )

    features = get_features(
        global_explanation
    )

    assert isinstance(
        features,
        list,
    )

    assert len(
        features
    ) > 0


# ============================================================
# 2. TRI PAR IMPORTANCE
# ============================================================


def test_global_features_are_sorted_by_importance(
    global_explanation,
):
    features = get_features(
        global_explanation
    )

    values = [
        float(
            feature[
                "mean_absolute_shap"
            ]
        )
        for feature
        in features
    ]

    assert values == sorted(
        values,
        reverse=True,
    )


# ============================================================
# 3. IMPORTANCE RELATIVE ≈ 100 %
# ============================================================


def test_global_relative_importance_is_about_100_percent(
    global_explanation,
):
    features = get_features(
        global_explanation
    )

    percentages = [
        float(
            feature[
                "relative_importance_percent"
            ]
        )
        for feature
        in features
    ]

    assert sum(
        percentages
    ) == pytest.approx(
        100.0,
        abs=0.2,
    )


# ============================================================
# 4. VARIABLES MÉTIER UNIQUEMENT
# ============================================================


def test_global_explanation_uses_business_features(
    global_explanation,
):
    features = get_features(
        global_explanation
    )

    business_features = set(
        FEATURE_LABELS.keys()
    )

    returned_features = {
        feature[
            "feature"
        ]
        for feature
        in features
    }

    assert returned_features

    assert returned_features.issubset(
        business_features
    )

    # Le modèle métier complet comporte
    # 22 variables après engineering.
    assert len(
        returned_features
    ) <= 22


# ============================================================
# 5. RANGS SÉQUENTIELS
# ============================================================


def test_global_features_have_sequential_ranks(
    global_explanation,
):
    features = get_features(
        global_explanation
    )

    ranks = [
        feature[
            "rank"
        ]
        for feature
        in features
    ]

    assert ranks == list(
        range(
            1,
            len(features) + 1,
        )
    )


# ============================================================
# 6. SÉRIALISATION JSON
# ============================================================


def test_global_explanation_is_json_serializable(
    global_explanation,
):
    serialized = json.dumps(
        global_explanation,
        ensure_ascii=False,
    )

    assert isinstance(
        serialized,
        str,
    )

    assert len(
        serialized
    ) > 0


# ============================================================
# 7. SAMPLE_SIZE NE DÉPASSE PAS LES DONNÉES
# ============================================================


def test_sample_size_cannot_exceed_available_rows(
    reference_dataframe,
):
    small_dataframe = (
        reference_dataframe
        .head(5)
        .copy()
    )

    result = run_global_explanation(
        small_dataframe,
        sample_size=1000,
        top_n=22,
        random_state=42,
    )

    used_sample_size = (
        get_used_sample_size(
            result
        )
    )

    assert (
        used_sample_size
        == len(
            small_dataframe
        )
    )


# ============================================================
# 8. DATAFRAME VIDE REFUSÉ
# ============================================================


def test_global_explanation_rejects_empty_dataframe(
    reference_dataframe,
):
    empty_dataframe = (
        reference_dataframe
        .iloc[0:0]
        .copy()
    )

    with pytest.raises(
        ValueError
    ):
        run_global_explanation(
            empty_dataframe,
            sample_size=10,
            top_n=10,
            random_state=42,
        )


# ============================================================
# 9. SAMPLE_SIZE INVALIDE REFUSÉ
# ============================================================


def test_global_explanation_rejects_invalid_sample_size(
    reference_dataframe,
):
    with pytest.raises(
        ValueError
    ):
        run_global_explanation(
            reference_dataframe,
            sample_size=0,
            top_n=10,
            random_state=42,
        )


# ============================================================
# 10. COLONNE MANQUANTE REFUSÉE
# ============================================================


def test_global_explanation_rejects_missing_columns(
    reference_dataframe,
):
    invalid_dataframe = (
        reference_dataframe
        .drop(
            columns=[
                "Contract"
            ]
        )
        .copy()
    )

    with pytest.raises(
        ValueError
    ):
        run_global_explanation(
            invalid_dataframe,
            sample_size=10,
            top_n=10,
            random_state=42,
        )


# ============================================================
# 11. RÉGRESSION MATHÉMATIQUE :
#     mean(abs(sum(SHAP)))
# ============================================================


def test_business_shap_aggregation_preserves_signed_cancellation():
    """
    Les colonnes techniques correspondant à
    une même variable métier doivent être
    additionnées avec leur signe AVANT le
    calcul de la valeur absolue.

    Exemple :

        +2 et -1

    doit donner :

        abs(+2 + -1) = 1

    et non :

        abs(+2) + abs(-1) = 3
    """

    aggregate_function = getattr(
        global_explainability,
        "_aggregate_business_shap",
        None,
    )

    assert callable(
        aggregate_function
    ), (
        "La fonction "
        "_aggregate_business_shap() "
        "doit exister dans "
        "global_explainability.py."
    )

    technical_values = np.array(
        [
            [
                2.0,
                -1.0,
            ],
        ],
        dtype=float,
    )

    (
        mean_absolute_shap,
        mean_signed_shap,
    ) = aggregate_function(
        technical_values
    )

    assert (
        mean_absolute_shap
        == pytest.approx(
            1.0
        )
    )

    assert (
        mean_signed_shap
        == pytest.approx(
            1.0
        )
    )


# ============================================================
# 12. TEST MULTI-CLIENT POUR L'ORDRE DES OPÉRATIONS
# ============================================================


def test_business_shap_aggregation_uses_mean_after_absolute_value():
    """
    Vérifie également l'ordre des opérations
    avec plusieurs clients.

    Client 1 :
        +2 -1 = +1 -> abs = 1

    Client 2 :
        -3 +1 = -2 -> abs = 2

    Importance globale :
        mean(1, 2) = 1.5

    Contribution signée moyenne :
        mean(+1, -2) = -0.5
    """

    aggregate_function = getattr(
        global_explainability,
        "_aggregate_business_shap",
        None,
    )

    assert callable(
        aggregate_function
    )

    technical_values = np.array(
        [
            [
                2.0,
                -1.0,
            ],
            [
                -3.0,
                1.0,
            ],
        ],
        dtype=float,
    )

    (
        mean_absolute_shap,
        mean_signed_shap,
    ) = aggregate_function(
        technical_values
    )

    assert (
        mean_absolute_shap
        == pytest.approx(
            1.5
        )
    )

    assert (
        mean_signed_shap
        == pytest.approx(
            -0.5
        )
    )