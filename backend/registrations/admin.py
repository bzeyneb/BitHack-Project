from django.contrib import admin
from .models import RegistrationCategory, Registration, Payment

admin.site.register(RegistrationCategory)
admin.site.register(Registration)
admin.site.register(Payment)