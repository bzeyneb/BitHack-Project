from django.contrib import admin

from .models import EventATS, EventConfig, RegistrationInfo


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
