from django.contrib import admin
from .models import Attendance, Attestation, Document

admin.site.register(Attendance)
admin.site.register(Document)
admin.site.register(Attestation)
