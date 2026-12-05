from django.urls import path

from . import attestations

urlpatterns = [
    path("mine/", attestations.mine, name="attestation-mine"),
    path("events/<int:event_id>/issue/", attestations.issue, name="attestation-issue"),
    path("<uuid:code>/pdf/", attestations.pdf, name="attestation-pdf"),
]
