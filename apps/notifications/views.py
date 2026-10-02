from __future__ import annotations

from django.contrib.auth.decorators import (
    login_required,
)
from django.core.paginator import (
    Paginator,
)
from django.db.models import Q
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)
from django.urls import reverse
from django.utils.http import (
    url_has_allowed_host_and_scheme,
)
from django.views.decorators.http import (
    require_POST,
)

from .models import (
    AuditLog,
    Notification,
)
from .services import (
    create_audit_log,
    get_unread_notification_count,
    mark_all_notifications_read,
    mark_notification_read,
)


# ============================================================
# NOTIFICATIONS
# ============================================================


@login_required
def notification_list_view(
    request,
):
    status = (
        str(
            request.GET.get(
                "status",
                "all",
            )
            or "all"
        )
        .strip()
        .lower()
    )

    valid_statuses = {
        "all",
        "unread",
        "read",
    }

    if status not in valid_statuses:
        status = "all"

    notifications = (
        Notification.objects
        .filter(
            user=request.user
        )
        .order_by(
            "-created_at",
            "-id",
        )
    )

    if status == "unread":
        notifications = (
            notifications.filter(
                is_read=False
            )
        )

    elif status == "read":
        notifications = (
            notifications.filter(
                is_read=True
            )
        )

    paginator = Paginator(
        notifications,
        20,
    )

    page_obj = (
        paginator.get_page(
            request.GET.get(
                "page"
            )
        )
    )

    context = {
        "page_obj": page_obj,
        "current_status": status,
        "unread_count": (
            get_unread_notification_count(
                user=request.user
            )
        ),
    }

    return render(
        request,
        "notifications/list.html",
        context,
    )


# ============================================================
# MARQUER UNE NOTIFICATION
# ============================================================


@login_required
@require_POST
def notification_mark_read_view(
    request,
    pk,
):
    notification = (
        get_object_or_404(
            Notification,
            pk=pk,
            user=request.user,
        )
    )

    changed = (
        mark_notification_read(
            notification=(
                notification
            )
        )
    )

    if changed:
        create_audit_log(
            actor=request.user,
            request=request,
            event=(
                "notification.read"
            ),
            category=(
                AuditLog
                .CATEGORY_NOTIFICATION
            ),
            description=(
                "Une notification a "
                "été marquée comme lue."
            ),
            object_type=(
                "Notification"
            ),
            object_id=(
                notification.pk
            ),
        )

    fallback_url = reverse(
        "notifications:list"
    )

    next_url = (
        request.POST.get(
            "next"
        )
        or notification.url
        or fallback_url
    )

    if not (
        url_has_allowed_host_and_scheme(
            url=next_url,
            allowed_hosts={
                request.get_host()
            },
            require_https=(
                request.is_secure()
            ),
        )
    ):
        next_url = fallback_url

    return redirect(
        next_url
    )


# ============================================================
# MARQUER TOUT COMME LU
# ============================================================


@login_required
@require_POST
def notification_mark_all_read_view(
    request,
):
    updated_count = (
        mark_all_notifications_read(
            user=request.user
        )
    )

    if updated_count:
        create_audit_log(
            actor=request.user,
            request=request,
            event=(
                "notification.read_all"
            ),
            category=(
                AuditLog
                .CATEGORY_NOTIFICATION
            ),
            description=(
                f"{updated_count} notification(s) "
                "ont été marquées comme lues."
            ),
            metadata={
                "count": (
                    updated_count
                ),
            },
        )

    return redirect(
        "notifications:list"
    )


# ============================================================
# JOURNAL D'ACTIVITÉ PERSONNEL
# ============================================================


@login_required
def activity_list_view(
    request,
):
    category = (
        str(
            request.GET.get(
                "category",
                "all",
            )
            or "all"
        )
        .strip()
        .lower()
    )

    query = str(
        request.GET.get(
            "q",
            "",
        )
        or ""
    ).strip()[:100]

    valid_categories = {
        value
        for (
            value,
            _
        )
        in (
            AuditLog
            .CATEGORY_CHOICES
        )
    }

    if (
        category != "all"
        and category
        not in valid_categories
    ):
        category = "all"

    logs = (
        AuditLog.objects
        .filter(
            actor=request.user
        )
        .order_by(
            "-created_at",
            "-id",
        )
    )

    if category != "all":
        logs = logs.filter(
            category=category
        )

    if query:
        logs = logs.filter(
            Q(
                event__icontains=query
            )
            |
            Q(
                description__icontains=query
            )
            |
            Q(
                object_type__icontains=query
            )
            |
            Q(
                object_id__icontains=query
            )
        )

    paginator = Paginator(
        logs,
        30,
    )

    page_obj = (
        paginator.get_page(
            request.GET.get(
                "page"
            )
        )
    )

    context = {
        "page_obj": page_obj,
        "current_category": (
            category
        ),
        "search_query": query,
        "category_choices": (
            AuditLog
            .CATEGORY_CHOICES
        ),
    }

    return render(
        request,
        "activity/list.html",
        context,
    )