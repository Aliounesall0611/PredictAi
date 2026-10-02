from django.urls import path

from .api_views import (
    TokenCreateAPIView,
    TokenRevokeAPIView,
)


app_name = "api_accounts"


urlpatterns = [
    path(
        "token/",
        TokenCreateAPIView.as_view(),
        name="token",
    ),
    path(
        "token/revoke/",
        TokenRevokeAPIView.as_view(),
        name="token_revoke",
    ),
]