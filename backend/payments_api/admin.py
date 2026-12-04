from django.contrib import admin

from .models import (
    ArchiveDeposit,
    Attestation,
    Cancellation,
    CategoryOnlinePrice,
    EventATS,
    EventConfig,
    Lodging,
    LodgingBooking,
    OrganizationMember,
    RegistrationInfo,
    WaitingEntry,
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
    list_display = ("holder_name", "kind", "role_label",
                    "event", "issued_at", "is_revoked")
    list_filter = ("event", "kind", "is_revoked")
    search_fields = ("holder_name",)
    readonly_fields = ("code", "event", "kind", "ref_id",
                       "holder_name", "role_label", "issued_at")


@admin.register(CategoryOnlinePrice)
class CategoryOnlinePriceAdmin(admin.ModelAdmin):
    list_display = ("category", "price")


@admin.register(Cancellation)
class CancellationAdmin(admin.ModelAdmin):
    list_display = ("registration", "cancelled_at",
                    "was_paid", "refund_amount")
    list_filter = ("was_paid",)


@admin.register(WaitingEntry)
class WaitingEntryAdmin(admin.ModelAdmin):
    list_display = ("full_name", "email", "event",
                    "created_at", "notified_at", "converted_at")
    list_filter = ("event",)
    readonly_fields = ("token", "consent_at")


class LodgingBookingInline(admin.TabularInline):
    model = LodgingBooking
    extra = 0


@admin.register(Lodging)
class LodgingAdmin(admin.ModelAdmin):
    list_display = ("name", "event", "places")
    list_filter = ("event",)


@admin.register(ArchiveDeposit)
class ArchiveDepositAdmin(admin.ModelAdmin):
    list_display = ("event", "target", "reference",
                    "doi", "items", "deposited_at")
    list_filter = ("event", "target")
