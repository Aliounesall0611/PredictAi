from pathlib import Path

import joblib


# ============================================================
# CONFIGURATION
# ============================================================


PROJECT_ROOT = Path(
    __file__
).resolve().parent.parent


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


def print_object_info(
    name,
    obj,
):
    """
    Affiche les informations principales
    sur un objet Python / scikit-learn.
    """

    print(f"\n{name}")
    print("-" * len(name))

    print(
        "Type complet :",
        (
            f"{obj.__class__.__module__}."
            f"{obj.__class__.__name__}"
        ),
    )

    print(
        "Classe :",
        obj.__class__.__name__,
    )

    # --------------------------------------------------------
    # PARAMÈTRES SKLEARN
    # --------------------------------------------------------

    if hasattr(
        obj,
        "get_params",
    ):
        print(
            "Compatible API scikit-learn : Oui"
        )

    else:
        print(
            "Compatible API scikit-learn : "
            "Non détecté"
        )

    # --------------------------------------------------------
    # PREDICT
    # --------------------------------------------------------

    print(
        "Méthode predict :",
        hasattr(
            obj,
            "predict",
        ),
    )

    print(
        "Méthode predict_proba :",
        hasattr(
            obj,
            "predict_proba",
        ),
    )

    print(
        "Feature names :",
        hasattr(
            obj,
            "feature_names_in_",
        ),
    )

    if hasattr(
        obj,
        "feature_names_in_",
    ):
        try:
            print(
                "feature_names_in_ :",
                list(
                    obj.feature_names_in_
                ),
            )

        except Exception:
            print(
                "feature_names_in_ : "
                "présent mais non affichable"
            )

    print(
        "Nombre de features :",
        getattr(
            obj,
            "n_features_in_",
            "Non disponible",
        ),
    )


# ============================================================
# INSPECTION D'UN PIPELINE
# ============================================================


def inspect_pipeline(
    pipeline,
):
    section(
        "PIPELINE SCIKIT-LEARN"
    )

    print(
        "Nombre d'étapes :",
        len(
            pipeline.steps
        ),
    )

    for index, (
        step_name,
        step,
    ) in enumerate(
        pipeline.steps,
        start=1,
    ):
        print()
        print(
            f"Étape {index} : "
            f"{step_name}"
        )

        print_object_info(
            (
                "Objet de "
                f"l'étape {index}"
            ),
            step,
        )


# ============================================================
# INSPECTION D'UN DICTIONNAIRE
# ============================================================


def inspect_dictionary(
    artifact,
):
    section(
        "CONTENU DU DICTIONNAIRE"
    )

    print(
        "Clés disponibles :"
    )

    for key in artifact.keys():
        print(
            f" - {key}"
        )

    for key, value in (
        artifact.items()
    ):
        if value is None:
            continue

        print_object_info(
            f"Clé '{key}'",
            value,
        )

        if hasattr(
            value,
            "steps",
        ):
            inspect_pipeline(
                value
            )


# ============================================================
# DÉTECTION DU TYPE DE MODÈLE
# ============================================================


def detect_estimator_family(
    estimator,
):
    section(
        "DÉTECTION DU TYPE DE MODÈLE"
    )

    module_name = (
        estimator
        .__class__
        .__module__
        .lower()
    )

    class_name = (
        estimator
        .__class__
        .__name__
        .lower()
    )

    text = (
        module_name
        + " "
        + class_name
    )

    if (
        "xgboost"
        in text
    ):
        family = "XGBoost"

    elif (
        "lightgbm"
        in text
    ):
        family = "LightGBM"

    elif (
        "randomforest"
        in text
    ):
        family = "Random Forest"

    elif (
        "gradientboost"
        in text
    ):
        family = (
            "Gradient Boosting"
        )

    elif (
        "histgradient"
        in text
    ):
        family = (
            "Histogram Gradient Boosting"
        )

    elif (
        "logisticregression"
        in text
    ):
        family = (
            "Logistic Regression"
        )

    else:
        family = (
            "Famille non reconnue "
            "automatiquement"
        )

    print(
        "Famille détectée :",
        family,
    )

    print(
        "Module :",
        estimator
        .__class__
        .__module__,
    )

    print(
        "Classe :",
        estimator
        .__class__
        .__name__,
    )

    return family


# ============================================================
# RECHERCHE DU MODÈLE FINAL
# ============================================================


def find_final_estimator(
    artifact,
):
    """
    Essaie d'identifier le modèle final
    à expliquer avec SHAP.
    """

    # --------------------------------------------------------
    # PIPELINE DIRECT
    # --------------------------------------------------------

    if hasattr(
        artifact,
        "steps",
    ):
        if artifact.steps:
            return (
                artifact.steps[
                    -1
                ][1]
            )

    # --------------------------------------------------------
    # DICTIONNAIRE
    # --------------------------------------------------------

    if isinstance(
        artifact,
        dict,
    ):
        preferred_keys = [
            "model",
            "estimator",
            "classifier",
            "pipeline",
            "best_model",
        ]

        for key in preferred_keys:
            if key not in artifact:
                continue

            candidate = (
                artifact[
                    key
                ]
            )

            if candidate is None:
                continue

            if hasattr(
                candidate,
                "steps",
            ):
                if candidate.steps:
                    return (
                        candidate.steps[
                            -1
                        ][1]
                    )

            return candidate

    # --------------------------------------------------------
    # ESTIMATEUR DIRECT
    # --------------------------------------------------------

    return artifact


# ============================================================
# COMPATIBILITÉ SHAP
# ============================================================


def shap_recommendation(
    estimator,
):
    section(
        "RECOMMANDATION SHAP"
    )

    family = (
        detect_estimator_family(
            estimator
        )
    )

    tree_models = {
        "XGBoost",
        "LightGBM",
        "Random Forest",
        "Gradient Boosting",
        (
            "Histogram "
            "Gradient Boosting"
        ),
    }

    if family in tree_models:
        print()
        print(
            "Explainer recommandé : "
            "shap.TreeExplainer"
        )

        print(
            "Compatibilité probable : "
            "Très bonne"
        )

    elif (
        family
        == "Logistic Regression"
    ):
        print()
        print(
            "Explainer recommandé : "
            "shap.LinearExplainer"
        )

        print(
            "Compatibilité probable : "
            "Très bonne"
        )

    else:
        print()
        print(
            "Explainer recommandé : "
            "à confirmer après audit."
        )

        print(
            "Une utilisation de "
            "shap.Explainer peut être "
            "possible."
        )


# ============================================================
# PROGRAMME PRINCIPAL
# ============================================================


def main():
    section(
        "AUDIT SHAP — PREDICTAI"
    )

    print(
        "Artifact :",
        MODEL_PATH,
    )

    # --------------------------------------------------------
    # EXISTENCE DU FICHIER
    # --------------------------------------------------------

    if not MODEL_PATH.exists():
        print()
        print(
            "ERREUR : artifact "
            "introuvable."
        )

        print(
            "Chemin recherché :",
            MODEL_PATH,
        )

        return

    print(
        "Artifact trouvé : Oui"
    )

    print(
        "Taille :",
        (
            round(
                MODEL_PATH.stat().st_size
                / 1024
                / 1024,
                2,
            )
        ),
        "MB",
    )

    # --------------------------------------------------------
    # CHARGEMENT
    # --------------------------------------------------------

    section(
        "CHARGEMENT DU MODÈLE"
    )

    try:
        artifact = joblib.load(
            MODEL_PATH
        )

    except Exception as exc:
        print(
            "Impossible de charger "
            "l'artifact."
        )

        print(
            "Erreur :",
            type(exc).__name__,
            str(exc),
        )

        return

    print(
        "Chargement : OK"
    )

    print_object_info(
        "Artifact principal",
        artifact,
    )

    # --------------------------------------------------------
    # STRUCTURE
    # --------------------------------------------------------

    if isinstance(
        artifact,
        dict,
    ):
        inspect_dictionary(
            artifact
        )

    elif hasattr(
        artifact,
        "steps",
    ):
        inspect_pipeline(
            artifact
        )

    # --------------------------------------------------------
    # MODÈLE FINAL
    # --------------------------------------------------------

    section(
        "MODÈLE FINAL À EXPLIQUER"
    )

    estimator = (
        find_final_estimator(
            artifact
        )
    )

    print_object_info(
        "Estimateur final",
        estimator,
    )

    # --------------------------------------------------------
    # SHAP
    # --------------------------------------------------------

    shap_recommendation(
        estimator
    )

    # --------------------------------------------------------
    # VERSION SHAP
    # --------------------------------------------------------

    section(
        "INSTALLATION SHAP"
    )

    try:
        import shap

        print(
            "SHAP installé : Oui"
        )

        print(
            "Version SHAP :",
            shap.__version__,
        )

    except ImportError:
        print(
            "SHAP installé : Non"
        )

        print()
        print(
            "Ne l'installe pas encore : "
            "nous déciderons de la "
            "configuration après cet audit."
        )

    # --------------------------------------------------------
    # FIN
    # --------------------------------------------------------

    section(
        "AUDIT TERMINÉ"
    )

    print(
        "Copie maintenant toute la "
        "sortie de ce script pour "
        "la prochaine étape."
    )


if __name__ == "__main__":
    main()