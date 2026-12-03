from django.contrib import admin
from .models import Notification, AuditLog

admin.site.register(Notification)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "action",
        "actor",
        "target_type",
        "created_at"
    )

    list_filter = ("action", "created_at")

    readonly_fields = (
        "actor",
        "event",
        "action",
        "target_type",
        "target_id",
        "details",
        "created_at"
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False