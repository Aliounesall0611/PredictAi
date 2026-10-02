from pathlib import Path

import joblib
import shap


# ============================================================
# CONFIGURATION
# ============================================================


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)


MODEL_PATH = (
    PROJECT_ROOT
    / "artifacts"
    / "models"
    / "predictai_churn_v1.joblib"
)


# ============================================================
# AFFICHAGE
# ============================================================


def section(title):
    print()
    print("=" * 70)
    print(title)
    print("=" * 70)


# ============================================================
# CHARGEMENT
# ============================================================


def load_predictai_artifact():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Artifact introuvable : {MODEL_PATH}"
        )

    artifact = joblib.load(
        MODEL_PATH
    )

    if not isinstance(
        artifact,
        dict,
    ):
        raise TypeError(
            "L'artifact PredictAI devrait "
            "être un dictionnaire."
        )

    if "model" not in artifact:
        raise KeyError(
            "La clé 'model' est absente "
            "de l'artifact."
        )

    return artifact


# ============================================================
# MAPPING FEATURE TRANSFORMÉE
# → FEATURE MÉTIER
# ============================================================


def find_original_feature(
    transformed_name,
    original_features,
):
    """
    Essaie de retrouver la variable métier
    à l'origine d'une feature transformée.

    Exemples possibles :

    cat__Contract_Month-to-month
        -> Contract

    num__tenure
        -> tenure
    """

    # --------------------------------------------------------
    # SUPPRESSION DU PRÉFIXE COLUMNTRANSFORMER
    # --------------------------------------------------------

    clean_name = (
        transformed_name
        .split(
            "__",
            1,
        )[-1]
    )

    # --------------------------------------------------------
    # EXACT
    # --------------------------------------------------------

    if clean_name in original_features:
        return clean_name

    # --------------------------------------------------------
    # ONE-HOT ENCODING
    # --------------------------------------------------------
    #
    # On trie par longueur décroissante
    # pour éviter les correspondances
    # ambiguës.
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


# ============================================================
# PROGRAMME PRINCIPAL
# ============================================================


def main():
    section(
        "AUDIT DES FEATURES SHAP — PREDICTAI"
    )

    # --------------------------------------------------------
    # ARTIFACT
    # --------------------------------------------------------

    artifact = (
        load_predictai_artifact()
    )

    pipeline = artifact[
        "model"
    ]

    print(
        "Pipeline :",
        pipeline.__class__.__name__,
    )

    print(
        "Modèle :",
        artifact.get(
            "model_name",
            "Non défini",
        ),
    )

    print(
        "Version :",
        artifact.get(
            "version",
            "Non définie",
        ),
    )

    print(
        "Seuil :",
        artifact.get(
            "threshold",
            "Non défini",
        ),
    )

    # --------------------------------------------------------
    # ÉTAPES
    # --------------------------------------------------------

    section(
        "ÉTAPES DU PIPELINE"
    )

    print(
        list(
            pipeline.named_steps.keys()
        )
    )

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

    print(
        "\nPreprocessor :",
        preprocessor
        .__class__
        .__name__,
    )

    print(
        "Estimateur :",
        estimator
        .__class__
        .__name__,
    )

    # --------------------------------------------------------
    # FEATURES D'ENTRÉE
    # --------------------------------------------------------

    section(
        "22 FEATURES AVANT PREPROCESSING"
    )

    original_features = list(
        preprocessor.feature_names_in_
    )

    print(
        "Nombre :",
        len(
            original_features
        ),
    )

    for index, feature in enumerate(
        original_features,
        start=1,
    ):
        print(
            f"{index:02d}. {feature}"
        )

    # --------------------------------------------------------
    # TRANSFORMERS
    # --------------------------------------------------------

    section(
        "STRUCTURE DU COLUMNTRANSFORMER"
    )

    for (
        transformer_name,
        transformer,
        columns,
    ) in preprocessor.transformers_:

        print()
        print(
            "Transformer :",
            transformer_name,
        )

        print(
            "Type :",
            (
                transformer
                .__class__
                .__name__
                if transformer
                not in {
                    "drop",
                    "passthrough",
                }
                else transformer
            ),
        )

        print(
            "Colonnes :",
            list(columns)
            if not isinstance(
                columns,
                str,
            )
            else columns,
        )

    # --------------------------------------------------------
    # FEATURES APRÈS PREPROCESSING
    # --------------------------------------------------------

    section(
        "53 FEATURES APRÈS PREPROCESSING"
    )

    transformed_features = list(
        preprocessor
        .get_feature_names_out()
    )

    print(
        "Nombre :",
        len(
            transformed_features
        ),
    )

    for index, feature in enumerate(
        transformed_features,
        start=1,
    ):
        original = (
            find_original_feature(
                feature,
                original_features,
            )
        )

        print(
            f"{index:02d}. "
            f"{feature}"
            "  →  "
            f"{original or 'NON IDENTIFIÉE'}"
        )

    # --------------------------------------------------------
    # VÉRIFICATION DES DIMENSIONS
    # --------------------------------------------------------

    section(
        "VÉRIFICATION DES DIMENSIONS"
    )

    print(
        "Entrées du preprocessor :",
        len(
            original_features
        ),
    )

    print(
        "Sorties du preprocessor :",
        len(
            transformed_features
        ),
    )

    print(
        "Entrées attendues XGBoost :",
        getattr(
            estimator,
            "n_features_in_",
            "Non disponible",
        ),
    )

    dimensions_ok = (
        len(
            transformed_features
        )
        == getattr(
            estimator,
            "n_features_in_",
            -1,
        )
    )

    print(
        "Dimensions cohérentes :",
        dimensions_ok,
    )

    # --------------------------------------------------------
    # FEATURES NON MAPPÉES
    # --------------------------------------------------------

    section(
        "VÉRIFICATION DU MAPPING"
    )

    unmapped_features = []

    mapping = {}

    for feature in transformed_features:
        original = (
            find_original_feature(
                feature,
                original_features,
            )
        )

        if original is None:
            unmapped_features.append(
                feature
            )

            continue

        mapping.setdefault(
            original,
            [],
        ).append(
            feature
        )

    print(
        "Features transformées non identifiées :",
        len(
            unmapped_features
        ),
    )

    if unmapped_features:
        for feature in (
            unmapped_features
        ):
            print(
                " -",
                feature,
            )

    else:
        print(
            "Toutes les features ont été "
            "rattachées à une variable métier."
        )

    # --------------------------------------------------------
    # GROUPES
    # --------------------------------------------------------

    section(
        "REGROUPEMENT PAR FEATURE MÉTIER"
    )

    for original_feature in (
        original_features
    ):
        children = mapping.get(
            original_feature,
            [],
        )

        print()
        print(
            original_feature,
            f"({len(children)} sortie(s))",
        )

        for child in children:
            print(
                "   ->",
                child,
            )

    # --------------------------------------------------------
    # TREE EXPLAINER
    # --------------------------------------------------------

    section(
        "CRÉATION DU TREEEXPLAINER"
    )

    try:
        explainer = (
            shap.TreeExplainer(
                estimator
            )
        )

    except Exception as exc:
        print(
            "TreeExplainer : ÉCHEC"
        )

        print(
            "Type d'erreur :",
            type(exc).__name__,
        )

        print(
            "Message :",
            str(exc),
        )

        return

    print(
        "TreeExplainer : OK"
    )

    print(
        "Type :",
        explainer
        .__class__
        .__name__,
    )

    # --------------------------------------------------------
    # VALEUR DE BASE
    # --------------------------------------------------------

    section(
        "VALEUR DE BASE SHAP"
    )

    try:
        print(
            "expected_value :",
            explainer.expected_value,
        )

    except Exception as exc:
        print(
            "Non disponible :",
            str(exc),
        )

    # --------------------------------------------------------
    # BOOSTER XGBOOST
    # --------------------------------------------------------

    section(
        "XGBOOST BOOSTER"
    )

    try:
        booster = (
            estimator.get_booster()
        )

        print(
            "Nombre de features :",
            booster.num_features(),
        )

        print(
            "Feature names XGBoost :",
            booster.feature_names,
        )

    except Exception as exc:
        print(
            "Impossible d'inspecter "
            "le Booster :",
            str(exc),
        )

    # --------------------------------------------------------
    # RÉSUMÉ
    # --------------------------------------------------------

    section(
        "RÉSUMÉ"
    )

    print(
        "Features métier :",
        len(
            original_features
        ),
    )

    print(
        "Features XGBoost :",
        len(
            transformed_features
        ),
    )

    print(
        "Features non mappées :",
        len(
            unmapped_features
        ),
    )

    print(
        "TreeExplainer disponible : Oui"
    )

    print()
    print(
        "L'architecture SHAP peut maintenant "
        "être construite proprement."
    )


if __name__ == "__main__":
    main()