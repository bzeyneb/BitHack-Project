from django.urls import path
from . import attestations, editions, views

urlpatterns = [
    path("events/<int:event_id>/categories/", views.categories),
    path("events/<int:event_id>/register/", views.register),
    path("registrations/<uuid:reference>/pay/", views.pay),
    path("registrations/<uuid:reference>/receipt/", views.receipt),
    path("registrations/<uuid:reference>/verify/", views.verify),
    path("registrations/<uuid:reference>/badge/", views.badge),
    path("registrations/<uuid:reference>/status/", views.registration_status),
    path("registrations/<uuid:reference>/check-in/", views.check_in),
    path("registrations/<uuid:reference>/certificate/", views.certificate),
    path("certificates/<uuid:code>/verify/", views.verify_certificate),
    path("ats/login/", views.ats_login),
    path("ats/events/", views.ats_events),
    path("ats/events/<int:event_id>/registrations/", views.ats_registrations),
    path("ats/events/<int:event_id>/export/", views.ats_export_csv),
    path("webhook/", views.payment_webhook),
    path("org/events/<int:event_id>/registrations/", views.org_registrations),
    path("join/<uuid:token>/", views.join_online, name="join-online"),

    # M6 : Editions
    path("org/events/<int:event_id>/editions/", editions.editions_resume),
    path("org/events/<int:event_id>/participants.pdf", editions.participants_pdf),
    path("org/events/<int:event_id>/participants.csv", editions.participants_csv),
    path("org/events/<int:event_id>/emargement.pdf", editions.emargement_pdf),
    path("org/events/<int:event_id>/abstracts.pdf", editions.livre_resumes_pdf),
    path("org/events/<int:event_id>/attestations/",
         attestations.attestations_liste),
    path(
        "org/events/<int:event_id>/attestations/<str:kind>/<int:ref_id>.pdf",
        attestations.attestation_pdf,
    ),
    path("attestations/<uuid:code>/verify/", attestations.attestation_verify),
]
