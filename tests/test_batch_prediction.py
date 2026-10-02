from unittest.mock import patch

import pytest
from django.core.files.uploadedfile import (
    SimpleUploadedFile,
)
from django.urls import reverse

from apps.accounts.models import User
from apps.predictions.batch_services import (
    prepare_batch_upload,
    process_batch,
)
from apps.predictions.models import (
    Prediction,
    PredictionBatch,
)


# ============================================================
# CSV DE TEST
# ============================================================


CSV_HEADER = (
    "gender,SeniorCitizen,Partner,Dependents,"
    "tenure,PhoneService,MultipleLines,"
    "InternetService,OnlineSecurity,"
    "OnlineBackup,DeviceProtection,"
    "TechSupport,StreamingTV,"
    "StreamingMovies,Contract,"
    "PaperlessBilling,PaymentMethod,"
    "MonthlyCharges,TotalCharges\n"
)


VALID_ROW = (
    "Female,0,Yes,No,"
    "12,Yes,No,"
    "DSL,Yes,No,Yes,"
    "No,Yes,No,"
    "Month-to-month,Yes,"
    "Electronic check,"
    "70.50,846.00\n"
)


MOCK_PREDICTION_RESULT = {
    "prediction": 1,
    "prediction_label": "Churn",
    "churn_probability": 0.82,
    "churn_probability_percent": 82.0,
    "threshold": 0.45,
    "model_name": "PredictAI Churn Test",
    "model_version": "1.0.0",
}


# ============================================================
# MOCK SHAP
# ============================================================


def build_mock_explanation(
    *,
    customer_data,
    prediction_result,
):
    """
    Construit une explication SHAP factice
    cohérente avec la prédiction mockée
    par les tests Batch.

    Ces tests vérifient le flux Batch/Celery,
    pas les calculs mathématiques SHAP.
    """

    factor = {
        "feature": "Contract",
        "label": "Type de contrat",
        "description": (
            "Durée d'engagement du "
            "contrat du client."
        ),
        "raw_value": customer_data.get(
            "Contract"
        ),
        "value": "Mensuel",
        "shap_value": 0.5,
        "absolute_shap_value": 0.5,
        "contribution_share_percent": 100.0,
        "direction": "increase",
        "direction_label": (
            "Augmente le risque"
        ),
        "importance": "high",
        "importance_label": (
            "Influence forte"
        ),
        "is_engineered": False,
    }

    return {
        "schema_version": 1,
        "method": "SHAP TreeExplainer",
        "model_name": (
            prediction_result[
                "model_name"
            ]
        ),
        "model_version": (
            prediction_result[
                "model_version"
            ]
        ),
        "prediction": (
            prediction_result[
                "prediction"
            ]
        ),
        "prediction_label": (
            prediction_result[
                "prediction_label"
            ]
        ),
        "churn_probability": (
            prediction_result[
                "churn_probability"
            ]
        ),
        "churn_probability_percent": (
            prediction_result[
                "churn_probability_percent"
            ]
        ),
        "threshold": (
            prediction_result[
                "threshold"
            ]
        ),
        "base_value": 0.0,
        "raw_model_output": 0.0,
        "reconstructed_probability": (
            prediction_result[
                "churn_probability"
            ]
        ),
        "reconstructed_probability_percent": (
            prediction_result[
                "churn_probability_percent"
            ]
        ),
        "feature_count": 22,
        "transformed_feature_count": 53,
        "top_factors": [factor],
        "factors": [factor],
    }


@pytest.fixture(autouse=True)
def mock_batch_explanation():
    """
    Isole les tests Batch du véritable
    moteur SHAP.

    Depuis la Phase 9.5, process_batch()
    calcule également une explication SHAP.
    """

    with patch(
        (
            "apps.predictions."
            "batch_services."
            "build_prediction_explanation_snapshot"
        ),
        side_effect=build_mock_explanation,
    ) as mocked_explanation:
        yield mocked_explanation


# ============================================================
# FIXTURES
# ============================================================


@pytest.fixture(autouse=True)
def temporary_media_root(
    settings,
    tmp_path,
):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def batch_user(db):
    return User.objects.create_user(
        email="batch@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def other_batch_user(db):
    return User.objects.create_user(
        email="other-batch@test.com",
        password="StrongPass123!",
    )


@pytest.fixture
def logged_client(
    client,
    batch_user,
):
    client.force_login(
        batch_user
    )

    return client


def make_valid_csv(
    filename="clients.csv",
):
    return SimpleUploadedFile(
        filename,
        (
            CSV_HEADER
            + VALID_ROW
        ).encode(
            "utf-8"
        ),
        content_type="text/csv",
    )


# ============================================================
# AUTH
# ============================================================


@pytest.mark.django_db
def test_batch_requires_login(
    client,
):
    response = client.get(
        reverse(
            "predictions:batch"
        )
    )

    assert response.status_code == 302


@pytest.mark.django_db
def test_batch_page_loads(
    logged_client,
):
    response = logged_client.get(
        reverse(
            "predictions:batch"
        )
    )

    assert response.status_code == 200


# ============================================================
# PRÉPARATION
# ============================================================


@pytest.mark.django_db
def test_prepare_batch_upload_creates_pending_batch(
    batch_user,
):
    batch = prepare_batch_upload(
        uploaded_file=make_valid_csv(),
        user=batch_user,
    )

    assert (
        batch.status
        == PredictionBatch.STATUS_PENDING
    )

    assert batch.total_rows == 1
    assert batch.successful_rows == 0
    assert batch.failed_rows == 0

    assert (
        batch.original_filename
        == "clients.csv"
    )

    assert bool(
        batch.source_file
    )

    assert (
        batch.source_file.storage.exists(
            batch.source_file.name
        )
    )

    assert (
        Prediction.objects.filter(
            batch=batch
        ).count()
        == 0
    )


# ============================================================
# SERVICE SYNCHRONE INTERNE
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions."
    "batch_services.predict_churn"
)
def test_process_batch_uses_saved_csv(
    mocked_predict,
    batch_user,
):
    mocked_predict.return_value = (
        MOCK_PREDICTION_RESULT
    )

    batch = prepare_batch_upload(
        uploaded_file=make_valid_csv(),
        user=batch_user,
    )

    processed_batch = process_batch(
        batch_id=batch.pk
    )

    processed_batch.refresh_from_db()

    assert (
        processed_batch.status
        == PredictionBatch.STATUS_COMPLETED
    )

    assert (
        processed_batch.total_rows
        == 1
    )

    assert (
        processed_batch.successful_rows
        == 1
    )

    assert (
        processed_batch.failed_rows
        == 0
    )

    assert (
        processed_batch.progress_percent
        == 100.0
    )

    assert (
        Prediction.objects.filter(
            user=batch_user,
            batch=processed_batch,
        ).count()
        == 1
    )


# ============================================================
# UPLOAD ASYNCHRONE
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions."
    "batch_views."
    "process_batch_task.delay"
)
def test_valid_csv_queues_async_processing(
    mocked_delay,
    logged_client,
    batch_user,
):
    response = logged_client.post(
        reverse(
            "predictions:batch"
        ),
        {
            "csv_file": (
                make_valid_csv()
            )
        },
    )

    assert response.status_code == 302

    assert (
        PredictionBatch.objects.filter(
            user=batch_user
        ).count()
        == 1
    )

    batch = PredictionBatch.objects.get(
        user=batch_user
    )

    assert (
        batch.status
        == PredictionBatch.STATUS_PENDING
    )

    assert batch.total_rows == 1
    assert batch.successful_rows == 0
    assert batch.failed_rows == 0

    assert (
        Prediction.objects.filter(
            batch=batch
        ).count()
        == 0
    )

    mocked_delay.assert_called_once_with(
        batch.pk
    )


# ============================================================
# ERREUR BROKER
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions."
    "batch_views."
    "process_batch_task.delay"
)
def test_broker_failure_marks_batch_failed(
    mocked_delay,
    logged_client,
    batch_user,
):
    mocked_delay.side_effect = RuntimeError(
        "Redis unavailable"
    )

    response = logged_client.post(
        reverse(
            "predictions:batch"
        ),
        {
            "csv_file": (
                make_valid_csv()
            )
        },
    )

    assert response.status_code == 200

    batch = PredictionBatch.objects.get(
        user=batch_user
    )

    assert (
        batch.status
        == PredictionBatch.STATUS_FAILED
    )

    assert batch.completed_at is not None

    assert (
        "arrière-plan"
        in batch.error_message
    )


# ============================================================
# CSV INVALIDE
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions."
    "batch_views."
    "process_batch_task.delay"
)
def test_csv_missing_columns_is_rejected(
    mocked_delay,
    logged_client,
    batch_user,
):
    uploaded_file = SimpleUploadedFile(
        "bad.csv",
        (
            "gender,tenure\n"
            "Female,12\n"
        ).encode(
            "utf-8"
        ),
        content_type="text/csv",
    )

    response = logged_client.post(
        reverse(
            "predictions:batch"
        ),
        {
            "csv_file": uploaded_file
        },
    )

    assert response.status_code == 200

    assert (
        PredictionBatch.objects.filter(
            user=batch_user
        ).count()
        == 0
    )

    mocked_delay.assert_not_called()

    assert (
        "Colonnes obligatoires manquantes"
        in response.content.decode(
            "utf-8"
        )
    )


# ============================================================
# EN-TÊTES AVEC ESPACES
# ============================================================


@pytest.mark.django_db
@patch(
    "apps.predictions."
    "batch_services.predict_churn"
)
def test_csv_headers_are_trimmed(
    mocked_predict,
    batch_user,
):
    mocked_predict.return_value = (
        MOCK_PREDICTION_RESULT
    )

    spaced_header = (
        " gender , SeniorCitizen ,Partner,"
        "Dependents,tenure,PhoneService,"
        "MultipleLines,InternetService,"
        "OnlineSecurity,OnlineBackup,"
        "DeviceProtection,TechSupport,"
        "StreamingTV,StreamingMovies,"
        "Contract,PaperlessBilling,"
        "PaymentMethod,MonthlyCharges,"
        "TotalCharges\n"
    )

    uploaded_file = SimpleUploadedFile(
        "spaces.csv",
        (
            spaced_header
            + VALID_ROW
        ).encode(
            "utf-8"
        ),
        content_type="text/csv",
    )

    batch = prepare_batch_upload(
        uploaded_file=uploaded_file,
        user=batch_user,
    )

    batch = process_batch(
        batch_id=batch.pk
    )

    assert (
        batch.status
        == PredictionBatch.STATUS_COMPLETED
    )

    assert batch.successful_rows == 1


# ============================================================
# COLONNES DUPLIQUÉES
# ============================================================


@pytest.mark.django_db
def test_duplicate_csv_columns_are_rejected(
    logged_client,
    batch_user,
):
    duplicate_header = (
        "gender,gender,SeniorCitizen,"
        "Partner,Dependents,tenure,"
        "PhoneService,MultipleLines,"
        "InternetService,OnlineSecurity,"
        "OnlineBackup,DeviceProtection,"
        "TechSupport,StreamingTV,"
        "StreamingMovies,Contract,"
        "PaperlessBilling,PaymentMethod,"
        "MonthlyCharges,TotalCharges\n"
    )

    duplicate_row = (
        "Female,Female,0,Yes,No,"
        "12,Yes,No,DSL,Yes,No,"
        "Yes,No,Yes,No,"
        "Month-to-month,Yes,"
        "Electronic check,"
        "70.50,846.00\n"
    )

    uploaded_file = SimpleUploadedFile(
        "duplicate.csv",
        (
            duplicate_header
            + duplicate_row
        ).encode(
            "utf-8"
        ),
        content_type="text/csv",
    )

    response = logged_client.post(
        reverse(
            "predictions:batch"
        ),
        {
            "csv_file": uploaded_file
        },
    )

    assert response.status_code == 200

    assert (
        PredictionBatch.objects.filter(
            user=batch_user
        ).count()
        == 0
    )

    assert (
        "colonnes dupliquées"
        in response.content.decode(
            "utf-8"
        )
    )


# ============================================================
# PROGRESSION
# ============================================================


@pytest.mark.django_db
def test_batch_progress_properties(
    batch_user,
):
    batch = PredictionBatch.objects.create(
        user=batch_user,
        original_filename=(
            "progress.csv"
        ),
        status=(
            PredictionBatch.STATUS_PROCESSING
        ),
        total_rows=10,
        successful_rows=4,
        failed_rows=1,
    )

    assert batch.processed_rows == 5

    assert (
        batch.progress_percent
        == 50.0
    )


# ============================================================
# DÉTAIL
# ============================================================


@pytest.mark.django_db
def test_batch_detail_loads_for_owner(
    logged_client,
    batch_user,
):
    batch = PredictionBatch.objects.create(
        user=batch_user,
        original_filename=(
            "clients.csv"
        ),
        status=(
            PredictionBatch.STATUS_COMPLETED
        ),
        total_rows=1,
        successful_rows=1,
    )

    response = logged_client.get(
        reverse(
            "predictions:batch_detail",
            kwargs={
                "pk": batch.pk,
            },
        )
    )

    assert response.status_code == 200

    assert (
        "clients.csv"
        in response.content.decode(
            "utf-8"
        )
    )


@pytest.mark.django_db
def test_batch_detail_hidden_from_other_user(
    client,
    batch_user,
    other_batch_user,
):
    batch = PredictionBatch.objects.create(
        user=batch_user,
        original_filename=(
            "private.csv"
        ),
        status=(
            PredictionBatch.STATUS_COMPLETED
        ),
    )

    client.force_login(
        other_batch_user
    )

    response = client.get(
        reverse(
            "predictions:batch_detail",
            kwargs={
                "pk": batch.pk,
            },
        )
    )

    assert response.status_code == 404


# ============================================================
# TÉLÉCHARGEMENT
# ============================================================


@pytest.mark.django_db
def test_batch_download_hidden_from_other_user(
    client,
    batch_user,
    other_batch_user,
):
    batch = PredictionBatch.objects.create(
        user=batch_user,
        original_filename=(
            "private.csv"
        ),
        status=(
            PredictionBatch.STATUS_COMPLETED
        ),
    )

    client.force_login(
        other_batch_user
    )

    response = client.get(
        reverse(
            "predictions:batch_download",
            kwargs={
                "pk": batch.pk,
            },
        )
    )

    assert response.status_code == 404


# ============================================================
# HISTORIQUE
# ============================================================


@pytest.mark.django_db
def test_batch_history_requires_login(
    client,
):
    response = client.get(
        reverse(
            "predictions:batch_history"
        )
    )

    assert response.status_code == 302


@pytest.mark.django_db
def test_batch_history_only_contains_current_user(
    logged_client,
    batch_user,
    other_batch_user,
):
    PredictionBatch.objects.create(
        user=batch_user,
        original_filename="mine.csv",
        status=(
            PredictionBatch.STATUS_COMPLETED
        ),
    )

    PredictionBatch.objects.create(
        user=other_batch_user,
        original_filename="private.csv",
        status=(
            PredictionBatch.STATUS_COMPLETED
        ),
    )

    response = logged_client.get(
        reverse(
            "predictions:batch_history"
        )
    )

    assert response.status_code == 200

    content = response.content.decode(
        "utf-8"
    )

    assert "mine.csv" in content

    assert "private.csv" not in content


# ============================================================
# MODÈLE CSV
# ============================================================


@pytest.mark.django_db
def test_batch_template_download(
    logged_client,
):
    response = logged_client.get(
        reverse(
            "predictions:batch_template"
        )
    )

    assert response.status_code == 200

    assert (
        "text/csv"
        in response[
            "Content-Type"
        ]
    )

    content = response.content.decode(
        "utf-8-sig"
    )

    assert "SeniorCitizen" in content
    assert "MonthlyCharges" in content
    assert "TotalCharges" in content