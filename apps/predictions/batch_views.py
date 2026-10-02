import csv
import logging

from django.contrib.auth.decorators import (
    login_required,
)
from django.core.paginator import (
    Paginator,
)
from django.http import (
    HttpResponse,
    JsonResponse,
)
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)
from django.views.decorators.cache import (
    never_cache,
)
from django.views.decorators.http import (
    require_GET,
)

from .batch_forms import (
    BatchPredictionForm,
)
from .batch_services import (
    BatchProcessingError,
    REQUIRED_COLUMNS,
    mark_batch_failed,
    prepare_batch_upload,
)
from .models import PredictionBatch
from .tasks import process_batch_task


logger = logging.getLogger(
    __name__
)


# ============================================================
# IMPORT BATCH
# ============================================================


@login_required
def batch_upload_view(
    request,
):
    """
    Page principale du module Batch.

    Django prépare le fichier puis Celery
    effectue le traitement en arrière-plan.
    """

    processing_error = None

    if request.method == "POST":
        form = BatchPredictionForm(
            request.POST,
            request.FILES,
        )

        if form.is_valid():
            uploaded_file = (
                form.cleaned_data[
                    "csv_file"
                ]
            )

            try:
                batch = (
                    prepare_batch_upload(
                        uploaded_file=(
                            uploaded_file
                        ),
                        user=request.user,
                    )
                )

            except BatchProcessingError as exc:
                processing_error = str(
                    exc
                )

            else:
                try:
                    process_batch_task.delay(
                        batch.pk
                    )

                except Exception:
                    logger.exception(
                        "Impossible d'envoyer "
                        "le Batch %s à Celery.",
                        batch.pk,
                    )

                    error_message = (
                        "Le fichier a été enregistré, "
                        "mais le traitement en "
                        "arrière-plan n'a pas pu "
                        "être démarré. Vérifiez que "
                        "Redis et Celery sont "
                        "disponibles."
                    )

                    mark_batch_failed(
                        batch,
                        error_message,
                    )

                    processing_error = (
                        error_message
                    )

                else:
                    return redirect(
                        (
                            "predictions:"
                            "batch_detail"
                        ),
                        pk=batch.pk,
                    )

    else:
        form = BatchPredictionForm()

    recent_batches = (
        PredictionBatch.objects
        .filter(
            user=request.user
        )
        .order_by(
            "-created_at"
        )[:5]
    )

    return render(
        request,
        "predictions/batch.html",
        {
            "form": form,
            "processing_error": (
                processing_error
            ),
            "required_columns": (
                REQUIRED_COLUMNS
            ),
            "recent_batches": (
                recent_batches
            ),
        },
    )


# ============================================================
# HISTORIQUE
# ============================================================


@login_required
def batch_history_view(
    request,
):
    """
    Historique paginé des lots
    de l'utilisateur connecté.
    """

    batches_queryset = (
        PredictionBatch.objects
        .filter(
            user=request.user
        )
        .order_by(
            "-created_at"
        )
    )

    paginator = Paginator(
        batches_queryset,
        10,
    )

    page_number = request.GET.get(
        "page"
    )

    batches = paginator.get_page(
        page_number
    )

    return render(
        request,
        (
            "predictions/"
            "batch_history.html"
        ),
        {
            "batches": batches,
        },
    )


# ============================================================
# DÉTAIL
# ============================================================


@login_required
def batch_detail_view(
    request,
    pk,
):
    """
    Affiche l'état et les résultats
    d'un Batch.
    """

    batch = get_object_or_404(
        PredictionBatch,
        pk=pk,
        user=request.user,
    )

    predictions_queryset = (
        batch.predictions
        .order_by(
            "-created_at"
        )
    )

    paginator = Paginator(
        predictions_queryset,
        25,
    )

    page_number = request.GET.get(
        "page"
    )

    predictions = paginator.get_page(
        page_number
    )

    return render(
        request,
        (
            "predictions/"
            "batch_detail.html"
        ),
        {
            "batch": batch,
            "predictions": (
                predictions
            ),
        },
    )


# ============================================================
# STATUT TEMPS RÉEL
# ============================================================


@login_required
@require_GET
@never_cache
def batch_status_view(
    request,
    pk,
):
    """
    Retourne l'état courant d'un Batch
    au format JSON.

    Cet endpoint est interrogé
    périodiquement par JavaScript.

    Seul le propriétaire du Batch
    peut consulter son état.
    """

    batch = get_object_or_404(
        PredictionBatch,
        pk=pk,
        user=request.user,
    )

    is_finished = (
        batch.status
        in {
            PredictionBatch
            .STATUS_COMPLETED,
            PredictionBatch
            .STATUS_FAILED,
        }
    )

    return JsonResponse(
        {
            "batch_id": (
                batch.pk
            ),
            "status": (
                batch.status
            ),
            "status_label": (
                batch.get_status_display()
            ),
            "status_badge_class": (
                batch.status_badge_class
            ),
            "total_rows": (
                batch.total_rows
            ),
            "successful_rows": (
                batch.successful_rows
            ),
            "failed_rows": (
                batch.failed_rows
            ),
            "processed_rows": (
                batch.processed_rows
            ),
            "progress_percent": (
                batch.progress_percent
            ),
            "success_rate": (
                batch.success_rate
            ),
            "churn_count": (
                batch.churn_count
            ),
            "no_churn_count": (
                batch.no_churn_count
            ),
            "churn_rate": (
                batch.churn_rate
            ),
            "low_risk_count": (
                batch.low_risk_count
            ),
            "medium_risk_count": (
                batch.medium_risk_count
            ),
            "high_risk_count": (
                batch.high_risk_count
            ),
            "low_risk_percent": (
                batch.low_risk_percent
            ),
            "medium_risk_percent": (
                batch.medium_risk_percent
            ),
            "high_risk_percent": (
                batch.high_risk_percent
            ),
            "error_message": (
                batch.error_message
            ),
            "is_finished": (
                is_finished
            ),
            "is_completed": (
                batch.status
                == PredictionBatch
                .STATUS_COMPLETED
            ),
            "is_failed": (
                batch.status
                == PredictionBatch
                .STATUS_FAILED
            ),
        }
    )


# ============================================================
# EXPORT CSV
# ============================================================


@login_required
def batch_download_view(
    request,
    pk,
):
    """
    Exporte les prédictions réussies
    d'un lot au format CSV.
    """

    batch = get_object_or_404(
        PredictionBatch,
        pk=pk,
        user=request.user,
    )

    response = HttpResponse(
        content_type=(
            "text/csv; charset=utf-8"
        )
    )

    response[
        "Content-Disposition"
    ] = (
        'attachment; filename="'
        f"predictai_batch_{batch.pk}.csv"
        '"'
    )

    response.write(
        "\ufeff"
    )

    writer = csv.writer(
        response
    )

    headers = [
        *REQUIRED_COLUMNS,
        "prediction",
        "churn_probability",
        "risk_level",
        "model_name",
        "model_version",
    ]

    writer.writerow(
        headers
    )

    predictions = (
        batch.predictions
        .order_by(
            "created_at"
        )
    )

    for prediction in predictions:
        input_data = (
            prediction.input_data
        )

        row = [
            input_data.get(
                column,
                "",
            )
            for column
            in REQUIRED_COLUMNS
        ]

        row.extend(
            [
                (
                    prediction
                    .prediction_label
                ),
                (
                    prediction
                    .probability_percent
                ),
                (
                    prediction
                    .risk_level
                ),
                (
                    prediction
                    .model_name
                ),
                (
                    prediction
                    .model_version
                ),
            ]
        )

        writer.writerow(
            row
        )

    return response


# ============================================================
# MODÈLE CSV
# ============================================================


@login_required
def batch_template_download_view(
    request,
):
    """
    Télécharge un fichier CSV modèle
    directement compatible avec PredictAI.
    """

    response = HttpResponse(
        content_type=(
            "text/csv; charset=utf-8"
        )
    )

    response[
        "Content-Disposition"
    ] = (
        'attachment; filename="'
        'predictai_modele_clients.csv"'
    )

    response.write(
        "\ufeff"
    )

    writer = csv.writer(
        response
    )

    writer.writerow(
        REQUIRED_COLUMNS
    )

    writer.writerow(
        [
            "Male",
            "0",
            "Yes",
            "Yes",
            "60",
            "Yes",
            "Yes",
            "DSL",
            "Yes",
            "Yes",
            "Yes",
            "Yes",
            "No",
            "No",
            "Two year",
            "No",
            (
                "Bank transfer "
                "(automatic)"
            ),
            "65.20",
            "3912.00",
        ]
    )

    writer.writerow(
        [
            "Female",
            "0",
            "No",
            "No",
            "2",
            "Yes",
            "No",
            "Fiber optic",
            "No",
            "No",
            "No",
            "No",
            "Yes",
            "Yes",
            "Month-to-month",
            "Yes",
            "Electronic check",
            "95.50",
            "191.00",
        ]
    )

    return response