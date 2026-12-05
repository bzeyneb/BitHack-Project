from django import forms
from django.contrib import admin
from .models import (
    Event, Validation, CommitteeMember, Theme, EventTypePolicy,
    SubmissionDelayPolicy, EventBudgetItem, UniversityCalendarPeriod,
)

OFFICIAL_SCOPES = {
    'NATIONAL_CONFERENCE': ['NATIONAL'],
    'INTL_CONFERENCE': ['INTERNATIONAL'],
    'NATIONAL_COLLOQUIUM': ['NATIONAL'],
    'INTL_COLLOQUIUM': ['INTERNATIONAL'],
    'THEMATIC_SCHOOL': ['NATIONAL', 'INTERNATIONAL'],
    'STUDY_DAY': ['LOCAL'], 'SEMINAR': ['LOCAL'], 'WORKSHOP': ['LOCAL'],
    'DOCTORAL_DAY': ['LOCAL'], 'ROUND_TABLE': ['LOCAL'],
}


class EventTypePolicyForm(forms.ModelForm):
    class Meta:
        model = EventTypePolicy
        fields = '__all__'

    def clean(self):
        data = super().clean()
        kind = data.get('event_type')
        scopes = data.get('allowed_scopes')
        if kind not in OFFICIAL_SCOPES:
            self.add_error('event_type', 'Choisissez un type officiel du CDC.')
        elif not isinstance(scopes, list) or not all(isinstance(s, str) for s in scopes) or sorted(scopes) != sorted(OFFICIAL_SCOPES[kind]):
            self.add_error('allowed_scopes', 'Portées attendues : ' + ', '.join(OFFICIAL_SCOPES[kind]))
        return data


@admin.register(EventTypePolicy)
class EventTypePolicyAdmin(admin.ModelAdmin):
    form = EventTypePolicyForm
    list_display = ('event_type', 'allowed_scopes', 'is_active')
    list_filter = ('is_active',)
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SubmissionDelayPolicy)
class SubmissionDelayPolicyAdmin(admin.ModelAdmin):
    list_display = ('scope', 'minimum_days')
    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(Event)
admin.site.register(Validation)
admin.site.register(CommitteeMember)
admin.site.register(Theme)
admin.site.register(EventBudgetItem)
admin.site.register(UniversityCalendarPeriod)
