from django.contrib import admin

from .models import (
    RetrainingJob,
)


@admin.register(
    RetrainingJob
)
class RetrainingJobAdmin(
    admin.ModelAdmin
):
    list_display = (
        "id",
        "status",
        "requested_by",
        "original_filename",
        "registered_model_version",
        "created_at",
        "completed_at",
    )

    list_filter = (
        "status",
        "created_at",
    )

    search_fields = (
        "original_filename",
        "task_id",
        "mlflow_run_id",
        "registered_model_version",
        "requested_by__email",
    )

    readonly_fields = (
        "requested_by",
        "dataset",
        "original_filename",
        "target_column",
        "status",
        "task_id",
        "row_count",
        "train_rows",
        "validation_rows",
        "experiment_name",
        "registered_model_name",
        "mlflow_run_id",
        "registered_model_version",
        "threshold",
        "metrics",
        "parameters",
        "error_message",
        "created_at",
        "started_at",
        "completed_at",
    )

    ordering = (
        "-created_at",
    )

    date_hierarchy = (
        "created_at"
    )

    def has_add_permission(
        self,
        request,
    ):
        return False

    def has_change_permission(
        self,
        request,
        obj=None,
    ):
        return False