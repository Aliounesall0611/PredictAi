from django.urls import path

from .views import (
    activity_list_view,
    notification_list_view,
    notification_mark_all_read_view,
    notification_mark_read_view,
)


app_name = "notifications"


urlpatterns = [
    path(
        "notifications/",
        notification_list_view,
        name="list",
    ),

    path(
        (
            "notifications/"
            "<int:pk>/read/"
        ),
        notification_mark_read_view,
        name="mark_read",
    ),

    path(
        "notifications/read-all/",
        notification_mark_all_read_view,
        name="mark_all_read",
    ),

    path(
        "activity/",
        activity_list_view,
        name="activity",
    ),
]