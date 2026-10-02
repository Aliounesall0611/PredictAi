from django.contrib import admin

from .models import (
    AuditLog,
    Notification,
)


# ============================================================
# NOTIFICATIONS
# ============================================================


@admin.register(
    Notification
)
class NotificationAdmin(
    admin.ModelAdmin
):
    list_display = (
        "id",
        "user",
        "kind",
        "title",
        "is_read",
        "created_at",
    )

    list_filter = (
        "kind",
        "is_read",
        "created_at",
    )

    search_fields = (
        "user__email",
        "title",
        "message",
        "dedupe_key",
    )

    readonly_fields = (
        "created_at",
        "read_at",
    )

    date_hierarchy = (
        "created_at"
    )

    ordering = (
        "-created_at",
    )


# ============================================================
# AUDIT
# ============================================================


@admin.register(
    AuditLog
)
class AuditLogAdmin(
    admin.ModelAdmin
):
    list_display = (
        "id",
        "actor_email",
        "category",
        "event",
        "object_type",
        "object_id",
        "created_at",
    )

    list_filter = (
        "category",
        "event",
        "created_at",
    )

    search_fields = (
        "actor_email",
        "event",
        "description",
        "object_type",
        "object_id",
    )

    readonly_fields = (
        "actor",
        "actor_email",
        "event",
        "category",
        "description",
        "object_type",
        "object_id",
        "metadata",
        "ip_address",
        "user_agent",
        "created_at",
    )

    date_hierarchy = (
        "created_at"
    )

    ordering = (
        "-created_at",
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

    def has_delete_permission(
        self,
        request,
        obj=None,
    ):
        return False