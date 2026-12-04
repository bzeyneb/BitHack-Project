from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/payments/', include('payments_api.urls')),
    path('api/', include('api.urls')),
    path("api/", include("submissions.urls")),
]
