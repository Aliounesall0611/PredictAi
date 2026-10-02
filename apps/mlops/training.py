from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd

from django.conf import settings

from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient

from sklearn.compose import (
    ColumnTransformer,
)
from sklearn.ensemble import (
    GradientBoostingClassifier,
)
from sklearn.impute import (
    SimpleImputer,
)
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import (
    train_test_split,
)
from sklearn.pipeline import (
    Pipeline,
)
from sklearn.preprocessing import (
    OneHotEncoder,
    StandardScaler,
)


# ============================================================
# SCHÉMA PREDICTAI
# ============================================================


FEATURE_COLUMNS = [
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


NUMERIC_COLUMNS = [
    "tenure",
    "MonthlyCharges",
    "TotalCharges",
]


CATEGORICAL_COLUMNS = [
    column
    for column
    in FEATURE_COLUMNS
    if column
    not in NUMERIC_COLUMNS
]


POSITIVE_TARGET_VALUES = {
    "1",
    "yes",
    "true",
    "churn",
    "oui",
}


NEGATIVE_TARGET_VALUES = {
    "0",
    "no",
    "false",
    "no churn",
    "non",
    "stay",
}


# ============================================================
# RÉSULTAT
# ============================================================


@dataclass(
    frozen=True
)
class TrainingResult:
    run_id: str
    model_version: str

    row_count: int
    train_rows: int
    validation_rows: int

    threshold: float

    metrics: dict[
        str,
        float,
    ]

    parameters: dict[
        str,
        Any,
    ]


# ============================================================
# HASH DATASET
# ============================================================


def calculate_file_sha256(
    file_path,
) -> str:
    digest = sha256()

    with open(
        file_path,
        "rb",
    ) as file_handle:
        while True:
            block = (
                file_handle.read(
                    1024
                    * 1024
                )
            )

            if not block:
                break

            digest.update(
                block
            )

    return (
        digest.hexdigest()
    )


# ============================================================
# CIBLE
# ============================================================


def normalize_target(
    series: pd.Series,
) -> pd.Series:
    """
    Convertit Yes/No, Oui/Non, 1/0
    en cible binaire.
    """

    def convert(
        value,
    ):
        if pd.isna(
            value
        ):
            return np.nan

        text = str(
            value
        ).strip().lower()

        if (
            text
            in POSITIVE_TARGET_VALUES
        ):
            return 1

        if (
            text
            in NEGATIVE_TARGET_VALUES
        ):
            return 0

        return np.nan

    return series.map(
        convert
    )


# ============================================================
# CHARGEMENT / VALIDATION
# ============================================================


def prepare_training_data(
    *,
    csv_path,
    target_column="Churn",
):
    """
    Charge et valide le dataset.

    Aucun entraînement n'a encore lieu ici.
    """

    frame = pd.read_csv(
        csv_path
    )

    frame.columns = [
        str(
            column
        ).strip()
        for column
        in frame.columns
    ]

    required_columns = (
        FEATURE_COLUMNS
        + [
            target_column
        ]
    )

    missing_columns = [
        column
        for column
        in required_columns
        if column
        not in frame.columns
    ]

    if missing_columns:
        raise ValueError(
            (
                "Colonnes manquantes : "
                + ", ".join(
                    missing_columns
                )
            )
        )

    minimum_rows = int(
        getattr(
            settings,
            (
                "PREDICTAI_RETRAIN_"
                "MIN_ROWS"
            ),
            100,
        )
    )

    if (
        len(
            frame
        )
        < minimum_rows
    ):
        raise ValueError(
            (
                "Dataset trop petit : "
                f"{len(frame)} ligne(s). "
                f"Minimum requis : "
                f"{minimum_rows}."
            )
        )

    target = (
        normalize_target(
            frame[
                target_column
            ]
        )
    )

    if target.isna().any():
        invalid_count = int(
            target.isna().sum()
        )

        raise ValueError(
            (
                f"{invalid_count} valeur(s) "
                "de cible sont invalides."
            )
        )

    target = (
        target.astype(
            int
        )
    )

    class_counts = (
        target
        .value_counts()
    )

    if len(
        class_counts
    ) != 2:
        raise ValueError(
            (
                "La colonne cible doit "
                "contenir les deux classes."
            )
        )

    if (
        int(
            class_counts.min()
        )
        < 2
    ):
        raise ValueError(
            (
                "Chaque classe doit contenir "
                "au moins deux observations."
            )
        )

    features = (
        frame[
            FEATURE_COLUMNS
        ]
        .copy()
    )

    for column in (
        NUMERIC_COLUMNS
    ):
        features[
            column
        ] = pd.to_numeric(
            features[
                column
            ],
            errors="coerce",
        )

    for column in (
        CATEGORICAL_COLUMNS
    ):
        features[
            column
        ] = (
            features[
                column
            ]
            .astype(
                "string"
            )
        )

    return (
        features,
        target,
    )


# ============================================================
# PIPELINE
# ============================================================


def build_training_pipeline():
    numeric_pipeline = Pipeline(
        steps=[
            (
                "imputer",
                SimpleImputer(
                    strategy="median"
                ),
            ),
            (
                "scaler",
                StandardScaler(),
            ),
        ]
    )

    categorical_pipeline = (
        Pipeline(
            steps=[
                (
                    "imputer",
                    SimpleImputer(
                        strategy=(
                            "most_frequent"
                        )
                    ),
                ),
                (
                    "encoder",
                    OneHotEncoder(
                        handle_unknown=(
                            "ignore"
                        ),
                        sparse_output=False,
                    ),
                ),
            ]
        )
    )

    preprocessor = (
        ColumnTransformer(
            transformers=[
                (
                    "numeric",
                    numeric_pipeline,
                    NUMERIC_COLUMNS,
                ),
                (
                    "categorical",
                    categorical_pipeline,
                    CATEGORICAL_COLUMNS,
                ),
            ],
            remainder="drop",
        )
    )

    classifier = (
        GradientBoostingClassifier(
            random_state=42,
            n_estimators=150,
            learning_rate=0.05,
            max_depth=3,
        )
    )

    return Pipeline(
        steps=[
            (
                "preprocessor",
                preprocessor,
            ),
            (
                "classifier",
                classifier,
            ),
        ]
    )


# ============================================================
# THRESHOLD
# ============================================================


def select_threshold(
    *,
    y_true,
    probabilities,
) -> float:
    """
    Sélectionne le seuil maximisant le F1
    sur la validation.

    Le choix reste enregistré dans MLflow,
    mais n'est pas automatiquement déployé.
    """

    best_threshold = 0.50
    best_score = -1.0

    for threshold in (
        np.arange(
            0.20,
            0.71,
            0.01,
        )
    ):
        predictions = (
            probabilities
            >= threshold
        ).astype(
            int
        )

        score = (
            f1_score(
                y_true,
                predictions,
                zero_division=0,
            )
        )

        if (
            score
            > best_score
        ):
            best_score = (
                score
            )

            best_threshold = (
                float(
                    threshold
                )
            )

    return round(
        best_threshold,
        2,
    )


# ============================================================
# RETRAINING
# ============================================================


def train_and_register_candidate(
    *,
    csv_path,
    target_column,
    experiment_name,
    registered_model_name,
    job_id,
) -> TrainingResult:
    """
    Entraîne un candidat et l'enregistre
    dans MLflow.

    IMPORTANT :
    aucun alias champion n'est modifié ici.
    """

    (
        features,
        target,
    ) = prepare_training_data(
        csv_path=csv_path,
        target_column=(
            target_column
        ),
    )

    (
        x_train,
        x_validation,
        y_train,
        y_validation,
    ) = train_test_split(
        features,
        target,
        test_size=0.20,
        random_state=42,
        stratify=target,
    )

    pipeline = (
        build_training_pipeline()
    )

    pipeline.fit(
        x_train,
        y_train,
    )

    probabilities = (
        pipeline.predict_proba(
            x_validation
        )[:, 1]
    )

    threshold = (
        select_threshold(
            y_true=(
                y_validation
            ),
            probabilities=(
                probabilities
            ),
        )
    )

    predictions = (
        probabilities
        >= threshold
    ).astype(
        int
    )

    metrics = {
        "accuracy": round(
            float(
                accuracy_score(
                    y_validation,
                    predictions,
                )
            ),
            6,
        ),

        "precision": round(
            float(
                precision_score(
                    y_validation,
                    predictions,
                    zero_division=0,
                )
            ),
            6,
        ),

        "recall": round(
            float(
                recall_score(
                    y_validation,
                    predictions,
                    zero_division=0,
                )
            ),
            6,
        ),

        "f1": round(
            float(
                f1_score(
                    y_validation,
                    predictions,
                    zero_division=0,
                )
            ),
            6,
        ),

        "roc_auc": round(
            float(
                roc_auc_score(
                    y_validation,
                    probabilities,
                )
            ),
            6,
        ),
    }

    dataset_hash = (
        calculate_file_sha256(
            csv_path
        )
    )

    parameters = {
        "algorithm": (
            "GradientBoostingClassifier"
        ),
        "random_state": 42,
        "test_size": 0.20,
        "n_estimators": 150,
        "learning_rate": 0.05,
        "max_depth": 3,
        "feature_count": (
            len(
                FEATURE_COLUMNS
            )
        ),
        "target_column": (
            target_column
        ),
        "dataset_sha256": (
            dataset_hash
        ),
    }

    tracking_uri = (
        settings.MLFLOW_TRACKING_URI
    )

    mlflow.set_tracking_uri(
        tracking_uri
    )

    mlflow.set_experiment(
        experiment_name
    )

    with mlflow.start_run(
        run_name=(
            f"predictai-retrain-"
            f"{job_id}"
        ),
        tags={
            "predictai.job_id": (
                str(
                    job_id
                )
            ),
            "predictai.type": (
                "retraining"
            ),
            "predictai.candidate": (
                "true"
            ),
            "predictai.auto_promoted": (
                "false"
            ),
            "predictai.input_schema": (
                "raw19-v1"
            ),
        },
    ) as run:
        mlflow.log_params(
            parameters
        )

        mlflow.log_metrics(
            metrics
        )

        mlflow.log_metric(
            "threshold",
            threshold,
        )

        signature = (
            infer_signature(
                x_train,
                pipeline.predict_proba(
                    x_train
                )[:, 1],
            )
        )

        model_info = (
            mlflow.sklearn
            .log_model(
                sk_model=(
                    pipeline
                ),
                artifact_path=(
                    "model"
                ),
                registered_model_name=(
                    registered_model_name
                ),
                signature=(
                    signature
                ),
            )
        )

        run_id = (
            run.info.run_id
        )

    model_version = getattr(
        model_info,
        (
            "registered_model_"
            "version"
        ),
        None,
    )

    client = MlflowClient(
        tracking_uri=(
            tracking_uri
        )
    )

    if not model_version:
        versions = (
            client
            .search_model_versions(
                (
                    f"name="
                    f"'{registered_model_name}'"
                )
            )
        )

        matching = [
            version
            for version
            in versions
            if str(
                getattr(
                    version,
                    "run_id",
                    "",
                )
            )
            == str(
                run_id
            )
        ]

        if not matching:
            raise RuntimeError(
                (
                    "Le modèle a été entraîné "
                    "mais sa version MLflow "
                    "est introuvable."
                )
            )

        matching.sort(
            key=lambda item: int(
                item.version
            ),
            reverse=True,
        )

        model_version = (
            matching[
                0
            ].version
        )

    model_version = str(
        model_version
    )

    # --------------------------------------------------------
    # TAGS VERSION
    # --------------------------------------------------------

    version_tags = {
        "predictai.candidate": (
            "true"
        ),
        "predictai.threshold": (
            str(
                threshold
            )
        ),
        "predictai.dataset_sha256": (
            dataset_hash
        ),
        "predictai.input_schema": (
            "raw19-v1"
        ),
        "predictai.auto_promoted": (
            "false"
        ),
    }

    for (
        key,
        value,
    ) in version_tags.items():
        client.set_model_version_tag(
            name=(
                registered_model_name
            ),
            version=(
                model_version
            ),
            key=key,
            value=value,
        )

    return TrainingResult(
        run_id=str(
            run_id
        ),
        model_version=(
            model_version
        ),
        row_count=int(
            len(
                features
            )
        ),
        train_rows=int(
            len(
                x_train
            )
        ),
        validation_rows=int(
            len(
                x_validation
            )
        ),
        threshold=float(
            threshold
        ),
        metrics=metrics,
        parameters=parameters,
    )