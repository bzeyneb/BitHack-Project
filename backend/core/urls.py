from django.urls import path

from . import api

urlpatterns = [
    path("", api.notification_list, name="notification-list"),
    path("<int:pk>/read/", api.mark_read, name="notification-read"),
    path("read-all/", api.mark_all_read, name="notification-read-all"),
]
