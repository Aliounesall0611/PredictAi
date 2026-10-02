from django.urls import path

from . import views


app_name = "accounts"


urlpatterns = [
    path(
        "register/",
        views.register_view,
        name="register",
    ),
    path(
        "login/",
        views.login_view,
        name="login",
    ),
    path(
        "profile/",
        views.profile_view,
        name="profile",
    ),
    path(
        "profile/password/",
        views.change_password_view,
        name="change_password",
    ),
    path(
        "logout/",
        views.logout_view,
        name="logout",
    ),
]