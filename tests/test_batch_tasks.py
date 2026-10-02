from unittest.mock import patch



import pytest

from celery.exceptions import Retry

from django.core.files.uploadedfile import (

    SimpleUploadedFile,

)



from apps.accounts.models import User

from apps.ml_engine.exceptions import (

    MLEngineError,

)

from apps.predictions.batch_services import (

    BatchProcessingError,

    BatchRetryableError,

    prepare_batch_upload,

    process_batch,

)

from apps.predictions.models import (

    Prediction,

    PredictionBatch,

)

from apps.predictions.tasks import (

    process_batch_task,

)





# ============================================================

# CSV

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
    Construit une explication SHAP factice cohérente
    avec la prédiction mockée par les tests Batch.

    Ces tests vérifient le flux Batch/Celery et non
    les calculs SHAP eux-mêmes. Les tests dédiés à
    SHAP utilisent le véritable moteur d'explication.
    """

    factor = {
        "feature": "Contract",
        "label": "Type de contrat",
        "description": (
            "Durée d'engagement du contrat du client."
        ),
        "raw_value": customer_data.get(
            "Contract"
        ),
        "value": "Mensuel",
        "shap_value": 0.5,
        "absolute_shap_value": 0.5,
        "contribution_share_percent": 100.0,
        "direction": "increase",
        "direction_label": "Augmente le risque",
        "importance": "high",
        "importance_label": "Influence forte",
        "is_engineered": False,
    }

    return {
        "schema_version": 1,
        "method": "SHAP TreeExplainer",
        "model_name": prediction_result[
            "model_name"
        ],
        "model_version": prediction_result[
            "model_version"
        ],
        "prediction": prediction_result[
            "prediction"
        ],
        "prediction_label": prediction_result[
            "prediction_label"
        ],
        "churn_probability": prediction_result[
            "churn_probability"
        ],
        "churn_probability_percent": prediction_result[
            "churn_probability_percent"
        ],
        "threshold": prediction_result[
            "threshold"
        ],
        "base_value": 0.0,
        "raw_model_output": 0.0,
        "reconstructed_probability": prediction_result[
            "churn_probability"
        ],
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
    Isole les tests Batch du véritable moteur SHAP.

    Les anciennes suites Batch mockaient déjà
    predict_churn(). Depuis la Phase 9.5, le flux
    appelle aussi build_prediction_explanation_snapshot().
    On le mocke donc au même niveau d'abstraction.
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





@pytest.fixture(

    autouse=True

)

def temporary_media_root(

    settings,

    tmp_path,

):

    """

    Empêche les tests d'écrire les CSV

    dans le vrai dossier media.

    """



    settings.MEDIA_ROOT = (

        tmp_path

    )





@pytest.fixture

def batch_user(db):

    """

    Utilisateur utilisé dans les tests

    Celery Batch.

    """



    return User.objects.create_user(

        email=(

            "celery-batch@test.com"

        ),

        password=(

            "StrongPass123!"

        ),

    )





def make_valid_csv():

    """

    Construit un petit fichier CSV valide

    contenant un seul client.

    """



    return SimpleUploadedFile(

        "celery-clients.csv",

        (

            CSV_HEADER

            + VALID_ROW

        ).encode(

            "utf-8"

        ),

        content_type="text/csv",

    )





# ============================================================

# SUCCÈS

# ============================================================





@pytest.mark.django_db

@patch(

    "apps.predictions."

    "batch_services.predict_churn"

)

def test_process_batch_task_success(

    mocked_predict,

    batch_user,

):

    """

    Une tâche Celery valide doit

    terminer le Batch et créer

    une prédiction.

    """



    mocked_predict.return_value = (

        MOCK_PREDICTION_RESULT

    )



    batch = prepare_batch_upload(

        uploaded_file=(

            make_valid_csv()

        ),

        user=batch_user,

    )



    result = (

        process_batch_task.run(

            batch.pk

        )

    )



    batch.refresh_from_db()



    assert (

        batch.status

        == PredictionBatch

        .STATUS_COMPLETED

    )



    assert (

        batch.successful_rows

        == 1

    )



    assert (

        batch.failed_rows

        == 0

    )



    assert (

        batch.completed_at

        is not None

    )



    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 1

    )



    assert (

        result[

            "batch_id"

        ]

        == batch.pk

    )



    assert (

        result[

            "status"

        ]

        == PredictionBatch

        .STATUS_COMPLETED

    )





# ============================================================

# BATCH INEXISTANT

# ============================================================





@pytest.mark.django_db

def test_process_batch_task_missing_batch():

    """

    Un identifiant de Batch inexistant

    doit produire une erreur permanente.

    """



    with pytest.raises(

        BatchProcessingError

    ):

        process_batch_task.run(

            999999

        )





# ============================================================

# ANTI DOUBLE TRAITEMENT

# ============================================================





@pytest.mark.django_db

@patch(

    "apps.predictions."

    "batch_services.predict_churn"

)

def test_completed_batch_is_not_processed_twice(

    mocked_predict,

    batch_user,

):

    """

    Un Batch déjà terminé ne doit

    jamais être recalculé.

    """



    mocked_predict.return_value = (

        MOCK_PREDICTION_RESULT

    )



    batch = prepare_batch_upload(

        uploaded_file=(

            make_valid_csv()

        ),

        user=batch_user,

    )



    # --------------------------------------------------------

    # PREMIER TRAITEMENT

    # --------------------------------------------------------



    first_result = process_batch(

        batch_id=batch.pk,

    )



    assert (

        first_result.status

        == PredictionBatch

        .STATUS_COMPLETED

    )



    assert (

        mocked_predict.call_count

        == 1

    )



    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 1

    )



    # --------------------------------------------------------

    # SECOND TRAITEMENT

    # --------------------------------------------------------



    second_result = process_batch(

        batch_id=batch.pk,

    )



    assert (

        second_result.status

        == PredictionBatch

        .STATUS_COMPLETED

    )



    # Le moteur ML ne doit pas être

    # appelé une deuxième fois.

    assert (

        mocked_predict.call_count

        == 1

    )



    # Toujours une seule prédiction.

    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 1

    )





# ============================================================

# BATCH DÉJÀ EN COURS

# ============================================================





@pytest.mark.django_db

@patch(

    "apps.predictions."

    "batch_services.predict_churn"

)

def test_processing_batch_is_not_processed_again(

    mocked_predict,

    batch_user,

):

    """

    Un deuxième worker ne doit pas

    reprendre un Batch déjà PROCESSING.

    """



    batch = prepare_batch_upload(

        uploaded_file=(

            make_valid_csv()

        ),

        user=batch_user,

    )



    batch.status = (

        PredictionBatch

        .STATUS_PROCESSING

    )



    batch.save(

        update_fields=[

            "status",

        ]

    )



    result = process_batch(

        batch_id=batch.pk,

    )



    assert (

        result.status

        == PredictionBatch

        .STATUS_PROCESSING

    )



    mocked_predict.assert_not_called()





# ============================================================

# FICHIER SOURCE ABSENT

# ============================================================





@pytest.mark.django_db

def test_missing_source_file_marks_batch_failed(

    batch_user,

):

    """

    Un Batch sans fichier CSV source

    est une erreur permanente.

    """



    batch = (

        PredictionBatch.objects.create(

            user=batch_user,

            original_filename=(

                "missing.csv"

            ),

            status=(

                PredictionBatch

                .STATUS_PENDING

            ),

            total_rows=1,

        )

    )



    with pytest.raises(

        BatchProcessingError

    ):

        process_batch(

            batch_id=batch.pk,

        )



    batch.refresh_from_db()



    assert (

        batch.status

        == PredictionBatch

        .STATUS_FAILED

    )



    assert (

        batch.completed_at

        is not None

    )



    assert (

        "introuvable"

        in batch.error_message

    )





# ============================================================

# PANNE TEMPORAIRE DU MOTEUR ML

# ============================================================





@pytest.mark.django_db

@patch(

    "apps.predictions."

    "batch_services.predict_churn"

)

def test_ml_engine_failure_requests_retry(

    mocked_predict,

    batch_user,

):

    """

    Une panne temporaire du moteur ML

    doit demander un retry Celery.



    Important :

    process_batch_task.run() appelle

    directement la fonction de la tâche.



    Dans ce mode, le comportement interne

    de Celery concernant Task.retry()

    est différent d'un vrai worker.



    Nous remplaçons donc retry() par un mock

    qui lève explicitement Retry afin de

    tester correctement notre contrat.

    """



    mocked_predict.side_effect = (

        MLEngineError(

            "ML indisponible"

        )

    )



    batch = prepare_batch_upload(

        uploaded_file=(

            make_valid_csv()

        ),

        user=batch_user,

    )



    retry_exception = Retry(

        "Retry demandé pour le test"

    )



    with patch.object(

        process_batch_task,

        "retry",

        side_effect=retry_exception,

    ) as mocked_retry:



        with pytest.raises(

            Retry

        ):

            process_batch_task.run(

                batch.pk

            )



    batch.refresh_from_db()



    # --------------------------------------------------------

    # LE BATCH EST REPLACÉ EN ATTENTE

    # --------------------------------------------------------



    assert (

        batch.status

        == PredictionBatch

        .STATUS_PENDING

    )



    assert (

        batch.completed_at

        is None

    )



    assert (

        "nouvelle tentative"

        in batch.error_message.lower()

    )



    # --------------------------------------------------------

    # CELERY A BIEN REÇU UNE DEMANDE DE RETRY

    # --------------------------------------------------------



    mocked_retry.assert_called_once()



    retry_kwargs = (

        mocked_retry.call_args.kwargs

    )



    assert (

        isinstance(

            retry_kwargs[

                "exc"

            ],

            BatchRetryableError,

        )

    )



    # Première erreur :

    # 2 ** (0 + 1) = 2 secondes.

    assert (

        retry_kwargs[

            "countdown"

        ]

        == 2

    )



    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 0

    )





# ============================================================

# ERREUR TECHNIQUE INATTENDUE

# ============================================================





@pytest.mark.django_db

@patch(

    "apps.predictions."

    "batch_services.predict_churn"

)

def test_unexpected_failure_requests_retry(

    mocked_predict,

    batch_user,

):

    """

    Une erreur technique inattendue doit

    également demander un retry Celery.

    """



    mocked_predict.side_effect = (

        RuntimeError(

            "Erreur technique temporaire"

        )

    )



    batch = prepare_batch_upload(

        uploaded_file=(

            make_valid_csv()

        ),

        user=batch_user,

    )



    retry_exception = Retry(

        "Retry demandé pour le test"

    )



    with patch.object(

        process_batch_task,

        "retry",

        side_effect=retry_exception,

    ) as mocked_retry:



        with pytest.raises(

            Retry

        ):

            process_batch_task.run(

                batch.pk

            )



    batch.refresh_from_db()



    # --------------------------------------------------------

    # RETOUR EN PENDING

    # --------------------------------------------------------



    assert (

        batch.status

        == PredictionBatch

        .STATUS_PENDING

    )



    assert (

        batch.completed_at

        is None

    )



    assert (

        "nouvelle tentative"

        in batch.error_message.lower()

    )



    # --------------------------------------------------------

    # DEMANDE DE RETRY

    # --------------------------------------------------------



    mocked_retry.assert_called_once()



    retry_kwargs = (

        mocked_retry.call_args.kwargs

    )



    assert (

        isinstance(

            retry_kwargs[

                "exc"

            ],

            BatchRetryableError,

        )

    )



    assert (

        retry_kwargs[

            "countdown"

        ]

        == 2

    )



    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 0

    )





# ============================================================

# RETRY = NOUVEAU TRAITEMENT PROPRE

# ============================================================





@pytest.mark.django_db

@patch(

    "apps.predictions."

    "batch_services.predict_churn"

)

def test_retry_starts_from_clean_batch(

    mocked_predict,

    batch_user,

):

    """

    Une nouvelle tentative doit supprimer

    un éventuel résultat partiel avant

    de recommencer.

    """



    batch = prepare_batch_upload(

        uploaded_file=(

            make_valid_csv()

        ),

        user=batch_user,

    )



    # --------------------------------------------------------

    # ANCIEN RÉSULTAT PARTIEL

    # --------------------------------------------------------



    Prediction.objects.create(

        user=batch_user,

        batch=batch,

        input_data={

            "test": True,

        },

        prediction=1,

        prediction_label=(

            "Churn"

        ),

        churn_probability=0.80,

        risk_level=(

            Prediction.RISK_HIGH

        ),

        threshold=0.45,

        model_name="Old Model",

        model_version="old",

    )



    batch.successful_rows = 1



    batch.status = (

        PredictionBatch

        .STATUS_PENDING

    )



    batch.save(

        update_fields=[

            "successful_rows",

            "status",

        ]

    )



    # --------------------------------------------------------

    # NOUVELLE TENTATIVE

    # --------------------------------------------------------



    mocked_predict.return_value = (

        MOCK_PREDICTION_RESULT

    )



    result = process_batch(

        batch_id=batch.pk,

    )



    assert (

        result.status

        == PredictionBatch

        .STATUS_COMPLETED

    )



    # L'ancienne prédiction partielle

    # a été supprimée.

    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 1

    )



    prediction = (

        Prediction.objects.get(

            batch=batch

        )

    )



    assert (

        prediction.model_name

        == "PredictAI Churn Test"

    )



    assert (

        prediction.model_version

        == "1.0.0"

    )