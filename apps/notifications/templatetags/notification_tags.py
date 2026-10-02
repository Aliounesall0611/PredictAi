from django import template

from apps.notifications.services import (
    get_recent_notifications,
    get_unread_notification_count,
)


register = template.Library()


@register.inclusion_tag(
    (
        "includes/"
        "notification_menu.html"
    ),
    takes_context=True,
)
def notification_menu(
    context,
):
    """
    Widget réutilisable dans base.html.

    Aucun context processor supplémentaire
    n'est nécessaire.
    """

    request = (
        context.get(
            "request"
        )
    )

    if request is None:
        return {
            "notification_user": None,
            "notification_unread_count": 0,
            "notification_recent_items": [],
        }

    user = getattr(
        request,
        "user",
        None,
    )

    if (
        user is None
        or not getattr(
            user,
            "is_authenticated",
            False,
        )
    ):
        return {
            "notification_user": user,
            "notification_unread_count": 0,
            "notification_recent_items": [],
        }

    return {
        "notification_user": user,

        "notification_unread_count": (
            get_unread_notification_count(
                user=user
            )
        ),

        "notification_recent_items": (
            get_recent_notifications(
                user=user,
                limit=5,
            )
        ),
    }