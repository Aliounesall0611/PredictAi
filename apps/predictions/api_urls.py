from django.urls import path

from .api_views import (
    ModelInfoAPIView,
    PredictionAPIView,
    PredictionDetailAPIView,
    PredictionListAPIView,
    PredictionStatsAPIView,
)


app_name = "api_predictions"


urlpatterns = [
    path(
        "predict/",
        PredictionAPIView.as_view(),
        name="predict",
    ),

    path(
        "predictions/",
        PredictionListAPIView.as_view(),
        name="prediction_list",
    ),

    path(
        "predictions/<int:pk>/",
        PredictionDetailAPIView.as_view(),
        name="prediction_detail",
    ),

    path(
        "stats/",
        PredictionStatsAPIView.as_view(),
        name="stats",
    ),

    path(
        "model/",
        ModelInfoAPIView.as_view(),
        name="model_info",
    ),
]