from __future__ import annotations

import os
import sys
from pathlib import Path


# ============================================================
# INITIALISATION DU PROJET DJANGO
# ============================================================
#
# Quand ce fichier est lancé directement avec :
#
# python scripts/test_shap_business_explanations.py
#
# Python considère normalement "scripts/" comme
# dossier principal.
#
# On ajoute donc explicitement la racine de PredictAI
# afin que les imports "apps.*" et "config.*"
# fonctionnent correctement.
# ============================================================


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)


if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(
        0,
        str(PROJECT_ROOT),
    )


os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings",
)


import django

django.setup()


# ============================================================
# IMPORT PREDICTAI
# ============================================================


from apps.ml_engine.explainability import (  # noqa: E402
    explain_churn_prediction,
)


# ============================================================
# CLIENTS DE TEST
# ============================================================


CUSTOMERS = {
    "client_risque_eleve": {
        "gender": "Female",
        "SeniorCitizen": "No",
        "Partner": "No",
        "Dependents": "No",
        "tenure": 2,
        "PhoneService": "Yes",
        "MultipleLines": "No",
        "InternetService": "Fiber optic",
        "OnlineSecurity": "No",
        "OnlineBackup": "No",
        "DeviceProtection": "No",
        "TechSupport": "No",
        "StreamingTV": "Yes",
        "StreamingMovies": "Yes",
        "Contract": "Month-to-month",
        "PaperlessBilling": "Yes",
        "PaymentMethod": "Electronic check",
        "MonthlyCharges": 95.50,
        "TotalCharges": 191.00,
    },

    "client_intermediaire": {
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
    },

    "client_fidele": {
        "gender": "Male",
        "SeniorCitizen": "No",
        "Partner": "Yes",
        "Dependents": "Yes",
        "tenure": 60,
        "PhoneService": "Yes",
        "MultipleLines": "Yes",
        "InternetService": "DSL",
        "OnlineSecurity": "Yes",
        "OnlineBackup": "Yes",
        "DeviceProtection": "Yes",
        "TechSupport": "Yes",
        "StreamingTV": "No",
        "StreamingMovies": "No",
        "Contract": "Two year",
        "PaperlessBilling": "No",
        "PaymentMethod": (
            "Bank transfer (automatic)"
        ),
        "MonthlyCharges": 65.20,
        "TotalCharges": 3912.00,
    },
}


# ============================================================
# AFFICHAGE
# ============================================================


def separator():
    print(
        "\n"
        + "=" * 78
    )


def print_factor(
    position: int,
    factor: dict,
):
    print()

    print(
        f"{position}. "
        f"{factor['label']}"
    )

    print(
        "   Valeur :",
        factor[
            "value"
        ],
    )

    print(
        "   Direction :",
        factor[
            "direction_label"
        ],
    )

    print(
        "   Importance :",
        factor[
            "importance_label"
        ],
    )

    print(
        "   Part relative :",
        (
            f"{factor['contribution_share_percent']}"
            " %"
        ),
    )

    print(
        "   Feature interne :",
        factor[
            "feature"
        ],
    )

    print(
        "   Feature dérivée :",
        (
            "Oui"
            if factor[
                "is_engineered"
            ]
            else "Non"
        ),
    )

    print(
        "   SHAP brut :",
        factor[
            "shap_value"
        ],
    )


# ============================================================
# PROGRAMME PRINCIPAL
# ============================================================


def main():
    print(
        "PREDICTAI — ANALYSE MÉTIER "
        "DES EXPLICATIONS SHAP"
    )

    for (
        customer_name,
        customer_data,
    ) in CUSTOMERS.items():

        separator()

        print()

        print(
            "PROFIL :",
            customer_name,
        )

        explanation = (
            explain_churn_prediction(
                customer_data,
                top_n=8,
            )
        )

        print()

        print(
            "Prédiction :",
            explanation[
                "prediction_label"
            ],
        )

        print(
            "Probabilité de churn :",
            (
                f"{explanation['churn_probability_percent']}"
                " %"
            ),
        )

        print(
            "Seuil de décision :",
            round(
                explanation[
                    "threshold"
                ]
                * 100,
                2,
            ),
            "%",
        )

        print(
            "Probabilité reconstruite SHAP :",
            (
                f"{explanation['reconstructed_probability_percent']}"
                " %"
            ),
        )

        print()

        print(
            "TOP 8 FACTEURS"
        )

        for (
            position,
            factor,
        ) in enumerate(
            explanation[
                "top_factors"
            ],
            start=1,
        ):
            print_factor(
                position,
                factor,
            )

    separator()

    print()

    print(
        "Analyse terminée."
    )


if __name__ == "__main__":
    main()