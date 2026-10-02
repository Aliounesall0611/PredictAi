from datetime import timedelta

from unittest.mock import patch



import pytest

from django.core.files.uploadedfile import (

    SimpleUploadedFile,

)

from django.urls import reverse

from django.utils import timezone



from apps.accounts.models import User

from apps.predictions.batch_services import (

    prepare_batch_upload,

)

from apps.predictions.models import (

    Prediction,

    PredictionBatch,

)

from apps.predictions.tasks import (

    cleanup_old_batch_files_task,

    process_batch_task,

)





# ============================================================

# DONNÉES CSV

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





# tenure volontairement invalide.

INVALID_ROW = (

    "Male,0,Yes,No,"

    "abc,Yes,No,"

    "DSL,Yes,No,Yes,"

    "No,No,No,"

    "Month-to-month,Yes,"

    "Electronic check,"

    "60.00,600.00\n"

)





MOCK_PREDICTION_RESULT = {

    "prediction": 1,

    "prediction_label": "Churn",

    "churn_probability": 0.82,

    "churn_probability_percent": 82.0,

    "threshold": 0.45,

    "model_name": (

        "PredictAI Churn Test"

    ),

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

    Les fichiers CSV des tests sont

    stockés dans un dossier temporaire.



    Le vrai dossier media du projet

    n'est donc pas pollué.

    """



    settings.MEDIA_ROOT = (

        tmp_path

    )





@pytest.fixture

def integration_user(db):

    """

    Utilisateur propriétaire des Batchs.

    """



    return User.objects.create_user(

        email=(

            "batch-integration@test.com"

        ),

        password=(

            "StrongPass123!"

        ),

    )





@pytest.fixture

def other_integration_user(db):

    """

    Deuxième utilisateur utilisé pour

    vérifier l'isolation des données.

    """



    return User.objects.create_user(

        email=(

            "other-integration@test.com"

        ),

        password=(

            "StrongPass123!"

        ),

    )





@pytest.fixture

def integration_client(

    client,

    integration_user,

):

    """

    Client Django déjà authentifié.

    """



    client.force_login(

        integration_user

    )



    return client





# ============================================================

# HELPERS

# ============================================================





def make_csv(

    *rows,

    filename="integration.csv",

):

    """

    Construit dynamiquement un fichier CSV.



    Exemple :



    make_csv(

        VALID_ROW,

        INVALID_ROW,

    )

    """



    content = (

        CSV_HEADER

        + "".join(

            rows

        )

    )



    return SimpleUploadedFile(

        filename,

        content.encode(

            "utf-8"

        ),

        content_type="text/csv",

    )





# ============================================================

# 1. FLUX COMPLET :

# HTTP → CELERY → ML → DB → STATUS

# ============================================================





@pytest.mark.django_db

def test_complete_async_batch_flow(

    integration_client,

    integration_user,

):

    """

    Vérifie le parcours principal complet.



    1. L'utilisateur envoie un CSV.

    2. Django crée un Batch PENDING.

    3. Django programme la tâche Celery.

    4. On simule ensuite le worker.

    5. Le Batch devient COMPLETED.

    6. La prédiction existe.

    7. L'endpoint /status/ confirme 100 %.

    """



    with patch(

        (

            "apps.predictions."

            "batch_views."

            "process_batch_task.delay"

        )

    ) as mocked_delay:



        response = (

            integration_client.post(

                reverse(

                    "predictions:batch"

                ),

                {

                    "csv_file": (

                        make_csv(

                            VALID_ROW

                        )

                    ),

                },

            )

        )



    # --------------------------------------------------------

    # LA VUE REDIRIGE IMMÉDIATEMENT

    # --------------------------------------------------------



    assert (

        response.status_code

        == 302

    )



    # --------------------------------------------------------

    # LE BATCH EXISTE

    # --------------------------------------------------------



    batch = (

        PredictionBatch.objects.get(

            user=integration_user

        )

    )



    assert (

        batch.status

        == PredictionBatch

        .STATUS_PENDING

    )



    assert (

        batch.total_rows

        == 1

    )



    assert (

        batch.successful_rows

        == 0

    )



    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 0

    )



    # --------------------------------------------------------

    # LA TÂCHE A ÉTÉ PROGRAMMÉE

    # --------------------------------------------------------



    mocked_delay.assert_called_once_with(

        batch.pk

    )



    # --------------------------------------------------------

    # SIMULATION DU WORKER CELERY

    # --------------------------------------------------------



    with patch(

        (

            "apps.predictions."

            "batch_services."

            "predict_churn"

        ),

        return_value=(

            MOCK_PREDICTION_RESULT

        ),

    ):

        result = (

            process_batch_task.run(

                batch.pk

            )

        )



    batch.refresh_from_db()



    # --------------------------------------------------------

    # TRAITEMENT TERMINÉ

    # --------------------------------------------------------



    assert (

        batch.status

        == PredictionBatch

        .STATUS_COMPLETED

    )



    assert (

        batch.total_rows

        == 1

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

        batch.processed_rows

        == 1

    )



    assert (

        batch.progress_percent

        == 100.0

    )



    assert (

        batch.completed_at

        is not None

    )



    assert (

        batch.last_activity_at

        is not None

    )



    # --------------------------------------------------------

    # PRÉDICTION CRÉÉE

    # --------------------------------------------------------



    assert (

        Prediction.objects.filter(

            user=integration_user,

            batch=batch,

        ).count()

        == 1

    )



    # --------------------------------------------------------

    # RÉSULTAT CELERY

    # --------------------------------------------------------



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



    # --------------------------------------------------------

    # ENDPOINT DE STATUT

    # --------------------------------------------------------



    status_response = (

        integration_client.get(

            reverse(

                "predictions:batch_status",

                kwargs={

                    "pk": batch.pk,

                },

            )

        )

    )



    assert (

        status_response.status_code

        == 200

    )



    data = (

        status_response.json()

    )



    assert (

        data[

            "status"

        ]

        == "completed"

    )



    assert (

        data[

            "is_finished"

        ]

        is True

    )



    assert (

        data[

            "progress_percent"

        ]

        == 100.0

    )



    assert (

        data[

            "successful_rows"

        ]

        == 1

    )





# ============================================================

# 2. TRAITEMENT PARTIEL

# ============================================================





@pytest.mark.django_db

def test_batch_can_complete_with_invalid_rows(

    integration_user,

):

    """

    Un fichier peut contenir :



    - des clients valides ;

    - des clients invalides.



    Les lignes invalides ne doivent pas

    empêcher les autres lignes d'être

    prédites.

    """



    batch = prepare_batch_upload(

        uploaded_file=(

            make_csv(

                VALID_ROW,

                INVALID_ROW,

            )

        ),

        user=integration_user,

    )



    with patch(

        (

            "apps.predictions."

            "batch_services."

            "predict_churn"

        ),

        return_value=(

            MOCK_PREDICTION_RESULT

        ),

    ) as mocked_predict:



        result = (

            process_batch_task.run(

                batch.pk

            )

        )



    batch.refresh_from_db()



    # --------------------------------------------------------

    # UNE LIGNE VALIDE

    # UNE LIGNE INVALIDE

    # --------------------------------------------------------



    assert (

        batch.total_rows

        == 2

    )



    assert (

        batch.successful_rows

        == 1

    )



    assert (

        batch.failed_rows

        == 1

    )



    assert (

        batch.processed_rows

        == 2

    )



    assert (

        batch.progress_percent

        == 100.0

    )



    # --------------------------------------------------------

    # COMME AU MOINS UNE PRÉDICTION

    # EST VALIDE, LE LOT EST COMPLETED

    # --------------------------------------------------------



    assert (

        batch.status

        == PredictionBatch

        .STATUS_COMPLETED

    )



    # Le modèle ne doit être appelé

    # que pour la ligne valide.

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



    assert (

        "Ligne 3"

        in batch.error_message

    )



    assert (

        result[

            "failed_rows"

        ]

        == 1

    )





# ============================================================

# 3. TOUTES LES LIGNES SONT INVALIDES

# ============================================================





@pytest.mark.django_db

def test_batch_fails_when_all_rows_are_invalid(

    integration_user,

):

    """

    Si aucune ligne ne peut produire

    une prédiction, le Batch doit finir

    en FAILED.

    """



    batch = prepare_batch_upload(

        uploaded_file=(

            make_csv(

                INVALID_ROW

            )

        ),

        user=integration_user,

    )



    with patch(

        (

            "apps.predictions."

            "batch_services."

            "predict_churn"

        )

    ) as mocked_predict:



        result = (

            process_batch_task.run(

                batch.pk

            )

        )



    batch.refresh_from_db()



    assert (

        batch.total_rows

        == 1

    )



    assert (

        batch.successful_rows

        == 0

    )



    assert (

        batch.failed_rows

        == 1

    )



    assert (

        batch.processed_rows

        == 1

    )



    assert (

        batch.progress_percent

        == 100.0

    )



    assert (

        batch.status

        == PredictionBatch

        .STATUS_FAILED

    )



    # La validation Django échoue avant

    # d'appeler le modèle.

    mocked_predict.assert_not_called()



    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 0

    )



    assert (

        result[

            "status"

        ]

        == PredictionBatch

        .STATUS_FAILED

    )





# ============================================================

# 4. IDEMPOTENCE :

# LE MÊME BATCH DEUX FOIS

# ============================================================





@pytest.mark.django_db

def test_duplicate_celery_delivery_does_not_duplicate_predictions(

    integration_user,

):

    """

    Simule la réception du même message

    Celery deux fois.



    La deuxième exécution ne doit pas créer

    une deuxième Prediction.

    """



    batch = prepare_batch_upload(

        uploaded_file=(

            make_csv(

                VALID_ROW

            )

        ),

        user=integration_user,

    )



    with patch(

        (

            "apps.predictions."

            "batch_services."

            "predict_churn"

        ),

        return_value=(

            MOCK_PREDICTION_RESULT

        ),

    ) as mocked_predict:



        # Première réception.

        first_result = (

            process_batch_task.run(

                batch.pk

            )

        )



        # Deuxième réception du même Batch.

        second_result = (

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



    # --------------------------------------------------------

    # UNE SEULE EXÉCUTION ML

    # --------------------------------------------------------



    assert (

        mocked_predict.call_count

        == 1

    )



    # --------------------------------------------------------

    # UNE SEULE PRÉDICTION

    # --------------------------------------------------------



    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 1

    )



    assert (

        first_result[

            "status"

        ]

        == "completed"

    )



    assert (

        second_result[

            "status"

        ]

        == "completed"

    )





# ============================================================

# 5. ISOLATION ENTRE UTILISATEURS

# ============================================================





@pytest.mark.django_db

def test_batch_resources_are_private_to_owner(

    client,

    integration_user,

    other_integration_user,

):

    """

    Un utilisateur ne doit pouvoir consulter :



    - ni le détail ;

    - ni le statut JSON ;

    - ni le téléchargement



    d'un Batch appartenant à quelqu'un

    d'autre.

    """



    batch = prepare_batch_upload(

        uploaded_file=(

            make_csv(

                VALID_ROW

            )

        ),

        user=integration_user,

    )



    with patch(

        (

            "apps.predictions."

            "batch_services."

            "predict_churn"

        ),

        return_value=(

            MOCK_PREDICTION_RESULT

        ),

    ):

        process_batch_task.run(

            batch.pk

        )



    # Connexion du deuxième utilisateur.

    client.force_login(

        other_integration_user

    )



    # --------------------------------------------------------

    # DÉTAIL

    # --------------------------------------------------------



    detail_response = client.get(

        reverse(

            "predictions:batch_detail",

            kwargs={

                "pk": batch.pk,

            },

        )

    )



    assert (

        detail_response.status_code

        == 404

    )



    # --------------------------------------------------------

    # STATUT JSON

    # --------------------------------------------------------



    status_response = client.get(

        reverse(

            "predictions:batch_status",

            kwargs={

                "pk": batch.pk,

            },

        )

    )



    assert (

        status_response.status_code

        == 404

    )



    # --------------------------------------------------------

    # DOWNLOAD

    # --------------------------------------------------------



    download_response = client.get(

        reverse(

            "predictions:batch_download",

            kwargs={

                "pk": batch.pk,

            },

        )

    )



    assert (

        download_response.status_code

        == 404

    )





# ============================================================

# 6. LE NETTOYAGE DU CSV NE SUPPRIME

# PAS LES RÉSULTATS

# ============================================================





@pytest.mark.django_db

def test_cleanup_source_file_preserves_predictions_and_download(

    integration_client,

    integration_user,

):

    """

    Le fichier CSV source peut être supprimé

    après la période de conservation.



    Les résultats doivent néanmoins rester

    consultables et exportables car ils sont

    stockés dans PostgreSQL.

    """



    batch = prepare_batch_upload(

        uploaded_file=(

            make_csv(

                VALID_ROW,

                filename=(

                    "old-clients.csv"

                ),

            )

        ),

        user=integration_user,

    )



    with patch(

        (

            "apps.predictions."

            "batch_services."

            "predict_churn"

        ),

        return_value=(

            MOCK_PREDICTION_RESULT

        ),

    ):

        process_batch_task.run(

            batch.pk

        )



    batch.refresh_from_db()



    assert (

        batch.status

        == PredictionBatch

        .STATUS_COMPLETED

    )



    assert bool(

        batch.source_file

    )



    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 1

    )



    # --------------------------------------------------------

    # ON VIEILLIT ARTIFICIELLEMENT LE BATCH

    # --------------------------------------------------------



    old_date = (

        timezone.now()

        - timedelta(

            days=30

        )

    )



    PredictionBatch.objects.filter(

        pk=batch.pk

    ).update(

        completed_at=old_date

    )



    batch.refresh_from_db()



    # --------------------------------------------------------

    # NETTOYAGE

    # --------------------------------------------------------



    result = (

        cleanup_old_batch_files_task.run(

            retention_days=7

        )

    )



    batch.refresh_from_db()



    assert (

        result[

            "deleted_files"

        ]

        == 1

    )



    # Le fichier source a disparu.

    assert (

        batch.source_file.name

        == ""

    )



    # --------------------------------------------------------

    # MAIS LES PRÉDICTIONS EXISTENT TOUJOURS

    # --------------------------------------------------------



    assert (

        Prediction.objects.filter(

            batch=batch

        ).count()

        == 1

    )



    # --------------------------------------------------------

    # ET LE CSV DE RÉSULTATS RESTE EXPORTABLE

    # --------------------------------------------------------



    response = (

        integration_client.get(

            reverse(

                "predictions:batch_download",

                kwargs={

                    "pk": batch.pk,

                },

            )

        )

    )



    assert (

        response.status_code

        == 200

    )



    content = (

        response.content.decode(

            "utf-8-sig"

        )

    )



    assert (

        "prediction"

        in content

    )



    assert (

        "Churn"

        in content

    )



    assert (

        "PredictAI Churn Test"

        in content

    )





# ============================================================

# 7. PAGE FINALE APRÈS TRAITEMENT

# ============================================================





@pytest.mark.django_db

def test_completed_batch_detail_displays_results(

    integration_client,

    integration_user,

):

    """

    Une fois Celery terminé, la page

    de détail doit présenter le résultat

    final du Batch.

    """



    batch = prepare_batch_upload(

        uploaded_file=(

            make_csv(

                VALID_ROW

            )

        ),

        user=integration_user,

    )



    with patch(

        (

            "apps.predictions."

            "batch_services."

            "predict_churn"

        ),

        return_value=(

            MOCK_PREDICTION_RESULT

        ),

    ):

        process_batch_task.run(

            batch.pk

        )



    response = (

        integration_client.get(

            reverse(

                "predictions:batch_detail",

                kwargs={

                    "pk": batch.pk,

                },

            )

        )

    )



    assert (

        response.status_code

        == 200

    )



    content = (

        response.content.decode(

            "utf-8"

        )

    )



    assert (

        "Terminé"

        in content

    )



    assert (

        "Prédictions obtenues"

        in content

    )



    assert (

        "Départ probable"

        in content

    )



    assert (

        "82"

        in content

    )