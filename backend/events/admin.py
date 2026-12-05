from django.contrib import admin
from .models import Event, EventTypeRule, Validation, CommitteeMember, Theme

admin.site.register(Event)
admin.site.register(Validation)
admin.site.register(CommitteeMember)
admin.site.register(Theme)
admin.site.register(EventTypeRule)
from .models import OrganisationMember
admin.site.register(OrganisationMember)
from .models import CalendarPeriod
admin.site.register(CalendarPeriod)
from .models import Room
admin.site.register(Room)
