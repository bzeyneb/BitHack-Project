from django.contrib import admin
from .models import Event, Validation, CommitteeMember, Theme

admin.site.register(Event)
admin.site.register(Validation)
admin.site.register(CommitteeMember)
admin.site.register(Theme)