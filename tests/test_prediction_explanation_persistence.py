import pytest
from django.contrib.auth import (
    get_user_model,
)
from django.core.files.uploadedfile import (
    SimpleUploadedFile,
)
from django.test import Client
from django.urls import reverse

from apps.predictions.batch_services import (
    delete_batch_source_file,
    prepare_batch_upload,
    process_batch,
)
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


User = get_user_model()


# ============================================================
# DONNÉES CLIENT
# ============================================================


VALID_CUSTOMER = {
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
    "MonthlyCharges": "89.50",
    "TotalCharges": "1074.00",
}


CSV_CONTENT = (
    "gender,SeniorCitizen,Partner,Dependents,"
    "tenure,PhoneService,MultipleLines,"
    "InternetService,OnlineSecurity,"
    "OnlineBackup,DeviceProtection,"
    "TechSupport,StreamingTV,"
    "StreamingMovies,Contract,"
    "PaperlessBilling,PaymentMethod,"
    "MonthlyCharges,TotalCharges\n"
    "Female,0,Yes,No,12,Yes,No,"
    "Fiber optic,No,Yes,No,No,"
    "Yes,Yes,Month-to-month,Yes,"
    "Electronic check,89.50,1074.00\n"
)


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture
def explanation_user():
    return User.objects.create_user(
        email=(
            "shap-persistence@test.com"
        ),
        password=(
            "StrongPassword123!"
        ),
    )


@pytest.fixture
def authenticated_client(
    explanation_user,
):
    client = Client()

    client.force_login(
        explanation_user
    )

    return client


# ============================================================
# ANCIENNES PRÉDICTIONS
# ============================================================


@pytest.mark.django_db
def test_prediction_without_explanation_is_supported(
    explanation_user,
):
    """
    Une prédiction créée sans explication
    doit rester valide.

    C'est notamment le comportement attendu
    pour les prédictions historiques créées
    avant la Phase 9.
    """

    prediction = Prediction.objects.create(
        user=explanation_user,
        input_data={
            "gender": "Female",
        },
        prediction=(
            Prediction
            .PREDICTION_NO_CHURN
        ),
        prediction_label=(
            "No Churn"
        ),
        churn_probability=0.10,
        risk_level=(
            Prediction.RISK_LOW
        ),
        threshold=0.30,
        model_name="Legacy model",
        model_version="0.9.0",
    )

    prediction.refresh_from_db()

    assert (
        prediction.explanation
        == {}
    )

    assert (
        prediction.has_explanation
        is False
    )

    assert (
        prediction.explanation_top_factors
        == []
    )


# ============================================================
# PRÉDICTION INDIVIDUELLE
# ============================================================


@pytest.mark.django_db
def test_web_prediction_persists_shap_explanation(
    authenticated_client,
    explanation_user,
):
    response = (
        authenticated_client.post(
            reverse(
                "predictions:predict"
            ),
            data=VALID_CUSTOMER,
        )
    )

    assert (
        response.status_code
        == 200
    )

    prediction = (
        Prediction.objects
        .filter(
            user=explanation_user,
            batch__isnull=True,
        )
        .latest(
            "created_at"
        )
    )

    prediction.refresh_from_db()

    explanation = (
        prediction.explanation
    )

    assert (
        prediction.has_explanation
        is True
    )

    assert (
        explanation[
            "schema_version"
        ]
        == 1
    )

    assert (
        explanation[
            "method"
        ]
        == "SHAP TreeExplainer"
    )

    assert (
        explanation[
            "model_version"
        ]
        == prediction.model_version
    )

    assert (
        explanation[
            "model_name"
        ]
        == prediction.model_name
    )

    assert (
        explanation[
            "prediction"
        ]
        == prediction.prediction
    )

    assert (
        explanation[
            "churn_probability"
        ]
        == pytest.approx(
            prediction.churn_probability,
            abs=1e-6,
        )
    )

    assert (
        len(
            explanation[
                "top_factors"
            ]
        )
        == 5
    )

    assert (
        len(
            explanation[
                "factors"
            ]
        )
        == 22
    )

    assert (
        prediction.explanation_top_factors
        == explanation[
            "top_factors"
        ]
    )


# ============================================================
# PRÉDICTION BATCH
# ============================================================


@pytest.mark.django_db
def test_batch_prediction_persists_shap_explanation(
    explanation_user,
):
    uploaded_file = (
        SimpleUploadedFile(
            "shap_batch.csv",
            CSV_CONTENT.encode(
                "utf-8"
            ),
            content_type="text/csv",
        )
    )

    batch = prepare_batch_upload(
        uploaded_file=uploaded_file,
        user=explanation_user,
    )

    try:
        processed_batch = process_batch(
            batch_id=batch.pk,
        )

        processed_batch.refresh_from_db()

        assert (
            processed_batch.status
            == PredictionBatch
            .STATUS_COMPLETED
        )

        assert (
            processed_batch.successful_rows
            == 1
        )

        prediction = (
            Prediction.objects.get(
                batch=processed_batch
            )
        )

        explanation = (
            prediction.explanation
        )

        assert (
            prediction.has_explanation
            is True
        )

        assert (
            explanation[
                "schema_version"
            ]
            == 1
        )

        assert (
            explanation[
                "method"
            ]
            == "SHAP TreeExplainer"
        )

        assert (
            explanation[
                "model_version"
            ]
            == prediction.model_version
        )

        assert (
            explanation[
                "model_name"
            ]
            == prediction.model_name
        )

        assert (
            explanation[
                "prediction"
            ]
            == prediction.prediction
        )

        assert (
            explanation[
                "churn_probability"
            ]
            == pytest.approx(
                prediction.churn_probability,
                abs=1e-6,
            )
        )

        assert (
            len(
                explanation[
                    "top_factors"
                ]
            )
            == 5
        )

        assert (
            len(
                explanation[
                    "factors"
                ]
            )
            == 22
        )

    finally:
        batch.refresh_from_db()

        if batch.source_file:
            delete_batch_source_file(
                batch
            )