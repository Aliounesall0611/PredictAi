# Register your models here.
from django.contrib import admin

from .models import Prediction


@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "prediction_label",
        "churn_probability",
        "risk_level",
        "model_name",
        "model_version",
        "created_at",
    )

    list_filter = (
        "prediction",
        "risk_level",
        "model_name",
        "model_version",
        "created_at",
    )

    search_fields = (
        "user__email",
        "prediction_label",
        "model_name",
        "model_version",
    )

    readonly_fields = (
        "created_at",
    )

    ordering = (
        "-created_at",
    )