import logging

from django.contrib.auth.decorators import (
    login_required,
)
from django.shortcuts import (
    get_object_or_404,
    render,
)

from apps.ml_engine.exceptions import (
    InvalidPredictionInputError,
    MLEngineError,
)
from apps.ml_engine.services import (
    get_model_info,
    predict_churn,
)

from .explanation_services import (
    build_prediction_explanation_snapshot,
)
from .forms import ChurnPredictionForm
from .models import Prediction


logger = logging.getLogger(__name__)


# ============================================================
# NIVEAU DE RISQUE
# ============================================================


def get_risk_level(
    probability: float,
) -> str:
    """
    Retourne un niveau de risque destiné
    uniquement à l'affichage dans l'interface.

    Ces seuils ne remplacent pas le seuil
    de décision optimisé du modèle ML.
    """

    if probability < 0.30:
        return "low"

    if probability < 0.60:
        return "medium"

    return "high"


# ============================================================
# INFORMATIONS D'AFFICHAGE
# ============================================================


def add_display_information(
    result: dict,
) -> dict:
    """
    Ajoute au résultat du modèle les informations
    nécessaires à l'affichage dans le template.
    """

    risk_level = result[
        "risk_level"
    ]

    risk_display = {
        "low": {
            "label": "Risque faible",
            "text_class": (
                "text-success"
            ),
            "background_class": (
                "bg-success-subtle"
            ),
            "progress_class": (
                "bg-success"
            ),
            "icon": (
                "bi-shield-check"
            ),
        },
        "medium": {
            "label": "Risque modéré",
            "text_class": (
                "text-warning-emphasis"
            ),
            "background_class": (
                "bg-warning-subtle"
            ),
            "progress_class": (
                "bg-warning"
            ),
            "icon": (
                "bi-exclamation-circle"
            ),
        },
        "high": {
            "label": "Risque élevé",
            "text_class": (
                "text-danger"
            ),
            "background_class": (
                "bg-danger-subtle"
            ),
            "progress_class": (
                "bg-danger"
            ),
            "icon": (
                "bi-exclamation-triangle"
            ),
        },
    }

    current_risk = (
        risk_display[
            risk_level
        ]
    )

    result["risk_label"] = (
        current_risk["label"]
    )

    result["risk_text_class"] = (
        current_risk[
            "text_class"
        ]
    )

    result[
        "risk_background_class"
    ] = (
        current_risk[
            "background_class"
        ]
    )

    result[
        "risk_progress_class"
    ] = (
        current_risk[
            "progress_class"
        ]
    )

    result["risk_icon"] = (
        current_risk["icon"]
    )

    if result["prediction"] == 1:
        result[
            "prediction_display"
        ] = "Départ probable"

        result[
            "prediction_badge_class"
        ] = "text-bg-danger"

        result[
            "prediction_icon"
        ] = "bi-person-x"

    else:
        result[
            "prediction_display"
        ] = (
            "Client susceptible "
            "de rester"
        )

        result[
            "prediction_badge_class"
        ] = "text-bg-success"

        result[
            "prediction_icon"
        ] = "bi-person-check"

    return result


# ============================================================
# VUE DE PRÉDICTION
# ============================================================


@login_required
def predict_view(request):
    """
    Affiche le formulaire de prédiction.

    Lorsqu'une prédiction est calculée :

    1. le modèle calcule le churn ;
    2. SHAP explique cette même prédiction ;
    3. le snapshot est sauvegardé ;
    4. le résultat et son explication sont
       affichés immédiatement.

    L'explication SHAP n'est calculée qu'une
    seule fois.
    """

    prediction_result = None
    prediction_explanation = None
    created_prediction = None
    prediction_error = None

    if request.method == "POST":
        form = ChurnPredictionForm(
            request.POST
        )

        if form.is_valid():
            customer_data = (
                form.cleaned_data.copy()
            )

            # ----------------------------------------------------
            # CONVERSION DES DECIMAL
            # ----------------------------------------------------

            customer_data[
                "MonthlyCharges"
            ] = float(
                customer_data[
                    "MonthlyCharges"
                ]
            )

            customer_data[
                "TotalCharges"
            ] = float(
                customer_data[
                    "TotalCharges"
                ]
            )

            try:
                # ================================================
                # 1. PRÉDICTION ML
                # ================================================

                prediction_result = (
                    predict_churn(
                        customer_data
                    )
                )

                # ================================================
                # 2. EXPLICATION SHAP
                # ================================================
                #
                # Cette explication sera à la fois :
                #
                # - enregistrée en base ;
                # - affichée immédiatement.
                #
                # Aucun second calcul SHAP n'est effectué.
                # ================================================

                prediction_explanation = (
                    build_prediction_explanation_snapshot(
                        customer_data=(
                            customer_data
                        ),
                        prediction_result=(
                            prediction_result
                        ),
                    )
                )

                # ================================================
                # 3. NIVEAU DE RISQUE
                # ================================================

                prediction_result[
                    "risk_level"
                ] = get_risk_level(
                    prediction_result[
                        "churn_probability"
                    ]
                )

                # ================================================
                # 4. DONNÉES D'AFFICHAGE
                # ================================================

                prediction_result = (
                    add_display_information(
                        prediction_result
                    )
                )

                # ================================================
                # 5. PERSISTANCE
                # ================================================

                created_prediction = (
                    Prediction.objects.create(
                        user=request.user,
                        input_data=(
                            customer_data
                        ),
                        explanation=(
                            prediction_explanation
                        ),
                        prediction=(
                            prediction_result[
                                "prediction"
                            ]
                        ),
                        prediction_label=(
                            prediction_result[
                                "prediction_label"
                            ]
                        ),
                        churn_probability=(
                            prediction_result[
                                "churn_probability"
                            ]
                        ),
                        risk_level=(
                            prediction_result[
                                "risk_level"
                            ]
                        ),
                        threshold=(
                            prediction_result[
                                "threshold"
                            ]
                        ),
                        model_name=(
                            prediction_result[
                                "model_name"
                            ]
                        ),
                        model_version=(
                            prediction_result[
                                "model_version"
                            ]
                        ),
                    )
                )

            except (
                InvalidPredictionInputError
            ) as exc:
                prediction_result = None
                prediction_explanation = None
                created_prediction = None

                prediction_error = str(
                    exc
                )

            except MLEngineError:
                prediction_result = None
                prediction_explanation = None
                created_prediction = None

                prediction_error = (
                    "Le moteur de prédiction "
                    "ou d'explication est "
                    "temporairement indisponible."
                )

            except Exception:
                prediction_result = None
                prediction_explanation = None
                created_prediction = None

                logger.exception(
                    "Erreur inattendue pendant "
                    "la prédiction du churn."
                )

                prediction_error = (
                    "Une erreur inattendue est "
                    "survenue pendant le calcul "
                    "de la prédiction."
                )

    else:
        form = (
            ChurnPredictionForm()
        )

    # ========================================================
    # INFORMATIONS SUR LE MODÈLE
    # ========================================================

    try:
        model_info = (
            get_model_info()
        )

    except MLEngineError:
        model_info = None

    return render(
        request,
        "predictions/predict.html",
        {
            "form": form,
            "prediction_result": (
                prediction_result
            ),
            "prediction_explanation": (
                prediction_explanation
            ),
            "created_prediction": (
                created_prediction
            ),
            "prediction_error": (
                prediction_error
            ),
            "model_info": (
                model_info
            ),
        },
    )


# ============================================================
# LIBELLÉS DES DONNÉES CLIENT
# ============================================================


INPUT_FIELD_LABELS = {
    "gender": "Genre",
    "SeniorCitizen": (
        "Client senior"
    ),
    "Partner": (
        "Partenaire ou conjoint"
    ),
    "Dependents": (
        "Personnes à charge"
    ),
    "tenure": (
        "Ancienneté"
    ),
    "PhoneService": (
        "Service téléphonique"
    ),
    "MultipleLines": (
        "Plusieurs lignes"
    ),
    "InternetService": (
        "Service Internet"
    ),
    "OnlineSecurity": (
        "Sécurité en ligne"
    ),
    "OnlineBackup": (
        "Sauvegarde en ligne"
    ),
    "DeviceProtection": (
        "Protection des appareils"
    ),
    "TechSupport": (
        "Assistance technique"
    ),
    "StreamingTV": (
        "Streaming TV"
    ),
    "StreamingMovies": (
        "Streaming de films"
    ),
    "Contract": (
        "Type de contrat"
    ),
    "PaperlessBilling": (
        "Facturation électronique"
    ),
    "PaymentMethod": (
        "Mode de paiement"
    ),
    "MonthlyCharges": (
        "Frais mensuels"
    ),
    "TotalCharges": (
        "Montant total facturé"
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
    "Fiber optic": (
        "Fibre optique"
    ),
    "No internet service": (
        "Aucun service Internet"
    ),
    "Month-to-month": (
        "Mensuel"
    ),
    "One year": (
        "Un an"
    ),
    "Two year": (
        "Deux ans"
    ),
    "Electronic check": (
        "Chèque électronique"
    ),
    "Mailed check": (
        "Chèque envoyé par courrier"
    ),
    "Bank transfer (automatic)": (
        "Virement bancaire automatique"
    ),
    "Credit card (automatic)": (
        "Carte bancaire automatique"
    ),
}


# ============================================================
# ORDRE D'AFFICHAGE
# ============================================================


INPUT_FIELD_ORDER = [
    "gender",
    "SeniorCitizen",
    "Partner",
    "Dependents",
    "tenure",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "MonthlyCharges",
    "TotalCharges",
]


# ============================================================
# FORMATAGE DES DONNÉES
# ============================================================


def format_prediction_input(
    input_data,
):
    """
    Transforme les données brutes sauvegardées
    dans PostgreSQL en données adaptées
    à l'affichage.
    """

    formatted_data = []

    for (
        field_name
    ) in INPUT_FIELD_ORDER:

        if (
            field_name
            not in input_data
        ):
            continue

        raw_value = (
            input_data[
                field_name
            ]
        )

        display_value = (
            VALUE_TRANSLATIONS.get(
                raw_value,
                raw_value,
            )
        )

        # ----------------------------------------------------
        # INTERNET
        # ----------------------------------------------------

        if (
            field_name
            == "InternetService"
            and raw_value == "No"
        ):
            display_value = (
                "Aucun service Internet"
            )

        # ----------------------------------------------------
        # ANCIENNETÉ
        # ----------------------------------------------------

        if (
            field_name
            == "tenure"
        ):
            display_value = (
                f"{raw_value} mois"
            )

        # ----------------------------------------------------
        # MONTANTS
        # ----------------------------------------------------

        if (
            field_name
            in {
                "MonthlyCharges",
                "TotalCharges",
            }
        ):
            display_value = (
                f"{float(raw_value):.2f} $"
            )

        formatted_data.append(
            {
                "name": (
                    field_name
                ),
                "label": (
                    INPUT_FIELD_LABELS.get(
                        field_name,
                        field_name,
                    )
                ),
                "value": (
                    display_value
                ),
            }
        )

    return formatted_data


# ============================================================
# HISTORIQUE
# ============================================================


@login_required
def history_view(request):
    """
    Point d'entrée historique.

    La logique avancée de la Phase 12 est
    isolée dans history_views.py afin de ne
    pas mélanger historique, ML et SHAP.
    """

    from .history_views import (
        history_page_response,
    )

    return (
        history_page_response(
            request
        )
    )

# ============================================================
# DÉTAIL D'UNE PRÉDICTION
# ============================================================


@login_required
def prediction_detail_view(
    request,
    pk,
):
    """
    Affiche le détail d'une prédiction.

    L'utilisateur ne peut consulter
    que ses propres prédictions.
    """

    prediction = (
        get_object_or_404(
            Prediction,
            pk=pk,
            user=request.user,
        )
    )

    input_data = (
        format_prediction_input(
            prediction.input_data
        )
    )

    return render(
        request,
        "predictions/detail.html",
        {
            "prediction": (
                prediction
            ),
            "input_data": (
                input_data
            ),
        },
    )