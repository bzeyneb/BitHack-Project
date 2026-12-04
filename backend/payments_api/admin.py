from django.contrib import admin

from .models import (
    Attestation,
    CategoryOnlinePrice,
    EventATS,
    EventConfig,
    OrganizationMember,
    RegistrationInfo,
)


@admin.register(EventATS)
class EventATSAdmin(admin.ModelAdmin):
    list_display = ("user", "event")
    list_filter = ("event",)
    search_fields = ("user__username", "event__title")


@admin.register(EventConfig)
class EventConfigAdmin(admin.ModelAdmin):
    list_display = ("event", "capacity_onsite")


@admin.register(RegistrationInfo)
class RegistrationInfoAdmin(admin.ModelAdmin):
    list_display = ("registration", "mode", "consent_at")
    list_filter = ("mode",)
    readonly_fields = ("personal_token", "consent_at")


@admin.register(OrganizationMember)
class OrganizationMemberAdmin(admin.ModelAdmin):
    list_display = ("full_name", "role", "event")
    list_filter = ("event", "role")
    search_fields = ("full_name",)


@admin.register(Attestation)
class AttestationAdmin(admin.ModelAdmin):
    list_display = ("holder_name", "kind", "role_label", "event", "issued_at", "is_revoked")
    list_filter = ("event", "kind", "is_revoked")
    search_fields = ("holder_name",)
    readonly_fields = ("code", "event", "kind", "ref_id", "holder_name", "role_label", "issued_at")


@admin.register(CategoryOnlinePrice)
class CategoryOnlinePriceAdmin(admin.ModelAdmin):
    list_display = ("category", "price")
