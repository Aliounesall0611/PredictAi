from __future__ import annotations

import pandas as pd

from .exceptions import InvalidPredictionInputError


SERVICE_COLUMNS = [
    "PhoneService",
    "MultipleLines",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
]


AUTOMATIC_PAYMENT_METHODS = [
    "Bank transfer (automatic)",
    "Credit card (automatic)",
]


MODEL_INPUT_COLUMNS = [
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


ENGINEERED_COLUMNS = [
    "TenureGroup",
    "TotalServices",
    "AutomaticPayment",
]


FINAL_MODEL_COLUMNS = (
    MODEL_INPUT_COLUMNS
    + ENGINEERED_COLUMNS
)


def validate_input_columns(
    dataframe: pd.DataFrame,
) -> None:
    """
    Vérifie que toutes les colonnes nécessaires
    sont présentes avant la prédiction.
    """

    missing_columns = [
        column
        for column in MODEL_INPUT_COLUMNS
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise InvalidPredictionInputError(
            "Colonnes manquantes : "
            + ", ".join(missing_columns)
        )


def prepare_features(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """
    Reproduit exactement le Feature Engineering
    utilisé pendant l'entraînement du modèle.
    """

    if not isinstance(
        dataframe,
        pd.DataFrame,
    ):
        raise InvalidPredictionInputError(
            "Les données doivent être fournies "
            "sous forme de DataFrame pandas."
        )

    if dataframe.empty:
        raise InvalidPredictionInputError(
            "Le DataFrame ne peut pas être vide."
        )

    validate_input_columns(
        dataframe
    )

    features = dataframe[
        MODEL_INPUT_COLUMNS
    ].copy()

    # -----------------------------------------
    # Types numériques
    # -----------------------------------------

    numeric_columns = [
        "tenure",
        "MonthlyCharges",
        "TotalCharges",
    ]

    for column in numeric_columns:

        features[column] = pd.to_numeric(
            features[column],
            errors="raise",
        )


    # -----------------------------------------
    # SeniorCitizen
    # -----------------------------------------

    features["SeniorCitizen"] = (
        features["SeniorCitizen"]
        .replace(
            {
                0: "No",
                1: "Yes",
                "0": "No",
                "1": "Yes",
            }
        )
    )


    # -----------------------------------------
    # Nettoyage des chaînes
    # -----------------------------------------

    object_columns = (
        features
        .select_dtypes(
            include=[
                "object",
                "string",
            ]
        )
        .columns
    )

    for column in object_columns:

        features[column] = (
            features[column]
            .astype(str)
            .str.strip()
        )


    # -----------------------------------------
    # TenureGroup
    # -----------------------------------------

    features["TenureGroup"] = pd.cut(
        features["tenure"],
        bins=[
            -1,
            6,
            12,
            24,
            48,
            72,
        ],
        labels=[
            "0-6 months",
            "7-12 months",
            "13-24 months",
            "25-48 months",
            "49-72 months",
        ],
    )


    # -----------------------------------------
    # TotalServices
    # -----------------------------------------

    features["TotalServices"] = (
        features[SERVICE_COLUMNS]
        .eq("Yes")
        .sum(axis=1)
    )


    # -----------------------------------------
    # AutomaticPayment
    # -----------------------------------------

    features["AutomaticPayment"] = (
        features["PaymentMethod"]
        .isin(
            AUTOMATIC_PAYMENT_METHODS
        )
        .astype(int)
    )


    if (
        features["TenureGroup"]
        .isna()
        .any()
    ):
        raise InvalidPredictionInputError(
            "La valeur de tenure doit être "
            "comprise entre 0 et 72."
        )


    return features[
        FINAL_MODEL_COLUMNS
    ]