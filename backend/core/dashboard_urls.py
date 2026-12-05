from django.urls import path

from . import dashboards

urlpatterns = [
    path("organizer/", dashboards.organizer, name="dashboard-organizer"),
    path("faculty/", dashboards.faculty, name="dashboard-faculty"),
    path("rectorate/", dashboards.rectorate, name="dashboard-rectorate"),
]
