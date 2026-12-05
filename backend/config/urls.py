from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
    path("api/m1/", include("events.urls")),
    path("api-auth/", include("rest_framework.urls")),
]