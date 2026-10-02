from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)
from django.views.decorators.http import (
    require_POST,
)

from apps.notifications.models import (
    AuditLog,
    Notification,
)
from apps.notifications.services import (
    create_audit_log,
    create_notification,
)

from .forms import (
    RetrainingJobForm,
)
from .mlflow_service import (
    MLflowRegistryError,
    get_registry_snapshot,
    promote_model_version,
)
from .models import (
    RetrainingJob,
)
from .permissions import (
    staff_required,
)
from .tasks import (
    retrain_model_task,
)


# ============================================================
# DASHBOARD MLOPS
# ============================================================


@staff_required
def mlops_dashboard_view(
    request,
):
    registry = (
        get_registry_snapshot()
    )

    recent_jobs = (
        RetrainingJob.objects
        .select_related(
            "requested_by"
        )
        .all()[:20]
    )

    context = {
        "form": (
            RetrainingJobForm()
        ),

        "registry": (
            registry
        ),

        "recent_jobs": (
            recent_jobs
        ),

        "model_source": (
            settings
            .PREDICTAI_MODEL_SOURCE
        ),

        "mlflow_model_uri": (
            settings
            .PREDICTAI_MLFLOW_MODEL_URI
        ),

        "registered_model_name": (
            settings
            .MLFLOW_REGISTERED_MODEL_NAME
        ),

        "registered_model_alias": (
            settings
            .MLFLOW_REGISTERED_MODEL_ALIAS
        ),
    }

    return render(
        request,
        "mlops/dashboard.html",
        context,
    )


# ============================================================
# LANCER UN RETRAINING
# ============================================================


@staff_required
@require_POST
def start_retraining_view(
    request,
):
    form = RetrainingJobForm(
        request.POST,
        request.FILES,
    )

    if not form.is_valid():
        registry = (
            get_registry_snapshot()
        )

        context = {
            "form": form,

            "registry": (
                registry
            ),

            "recent_jobs": (
                RetrainingJob.objects
                .select_related(
                    "requested_by"
                )
                .all()[:20]
            ),

            "model_source": (
                settings
                .PREDICTAI_MODEL_SOURCE
            ),

            "mlflow_model_uri": (
                settings
                .PREDICTAI_MLFLOW_MODEL_URI
            ),

            "registered_model_name": (
                settings
                .MLFLOW_REGISTERED_MODEL_NAME
            ),

            "registered_model_alias": (
                settings
                .MLFLOW_REGISTERED_MODEL_ALIAS
            ),
        }

        return render(
            request,
            "mlops/dashboard.html",
            context,
            status=400,
        )

    job = form.save(
        commit=False
    )

    job.requested_by = (
        request.user
    )

    job.original_filename = (
        request.FILES[
            "dataset"
        ].name
    )

    job.experiment_name = (
        settings
        .MLFLOW_EXPERIMENT_NAME
    )

    job.registered_model_name = (
        settings
        .MLFLOW_REGISTERED_MODEL_NAME
    )

    job.save()

    create_audit_log(
        actor=request.user,
        request=request,
        event=(
            "ml.retraining_requested"
        ),
        category=(
            AuditLog
            .CATEGORY_SYSTEM
        ),
        description=(
            (
                "Un réentraînement ML "
                "a été demandé."
            )
        ),
        object_type=(
            "RetrainingJob"
        ),
        object_id=(
            job.pk
        ),
        metadata={
            "filename": (
                job.original_filename
            ),
            "target_column": (
                job.target_column
            ),
        },
    )

    try:
        async_result = (
            retrain_model_task.delay(
                job.pk
            )
        )

        job.task_id = str(
            async_result.id
            or ""
        )

        job.save(
            update_fields=[
                "task_id"
            ]
        )

    except Exception as exc:
        job.status = (
            RetrainingJob
            .STATUS_FAILED
        )

        job.error_message = (
            (
                "Impossible d'envoyer "
                "la tâche à Celery : "
            )
            + str(
                exc
            )
        )[:5000]

        job.save(
            update_fields=[
                "status",
                "error_message",
            ]
        )

        messages.error(
            request,
            (
                "Le job a été créé, "
                "mais Celery est "
                "indisponible."
            ),
        )

        return redirect(
            "mlops:job_detail",
            pk=job.pk,
        )

    messages.success(
        request,
        (
            "Le réentraînement a été "
            "placé dans la file Celery."
        ),
    )

    return redirect(
        "mlops:job_detail",
        pk=job.pk,
    )


# ============================================================
# DÉTAIL JOB
# ============================================================


@staff_required
def job_detail_view(
    request,
    pk,
):
    job = get_object_or_404(
        RetrainingJob.objects
        .select_related(
            "requested_by"
        ),
        pk=pk,
    )

    return render(
        request,
        "mlops/job_detail.html",
        {
            "job": job,
        },
    )


# ============================================================
# PROMOTION / ROLLBACK
# ============================================================


@staff_required
@require_POST
def promote_version_view(
    request,
):
    version = str(
        request.POST.get(
            "version",
            "",
        )
        or ""
    ).strip()

    try:
        result = (
            promote_model_version(
                version=version
            )
        )

    except MLflowRegistryError as exc:
        messages.error(
            request,
            str(
                exc
            ),
        )

        return redirect(
            "mlops:dashboard"
        )

    create_audit_log(
        actor=request.user,
        request=request,
        event=(
            "ml.model_promoted"
        ),
        category=(
            AuditLog
            .CATEGORY_SYSTEM
        ),
        description=(
            (
                "L'alias du modèle ML "
                "a été modifié."
            )
        ),
        object_type=(
            "MLflowModelVersion"
        ),
        object_id=(
            result[
                "version"
            ]
        ),
        metadata={
            "model_name": (
                result[
                    "model_name"
                ]
            ),
            "alias": (
                result[
                    "alias"
                ]
            ),
            "previous_version": (
                result[
                    "previous_version"
                ]
            ),
            "new_version": (
                result[
                    "version"
                ]
            ),
        },
    )

    create_notification(
        user=request.user,
        kind=(
            Notification
            .KIND_INFO
        ),
        title=(
            "Version MLflow promue"
        ),
        message=(
            (
                f"L'alias "
                f"{result['alias']} "
                f"pointe maintenant vers "
                f"la version "
                f"{result['version']}."
            )
        ),
        url=(
            "/mlops/"
        ),
    )

    messages.success(
        request,
        (
            f"Version "
            f"{result['version']} "
            f"assignée à @"
            f"{result['alias']}."
        ),
    )

    return redirect(
        "mlops:dashboard"
    )