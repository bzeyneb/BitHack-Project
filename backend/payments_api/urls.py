from django.urls import path
from . import actes, attestations, editions, lodging, reports, views, waitlist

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

    # Bonus : liste d'attente et annulation (IN-05), hebergement (IN-06), rapport final (D-05)
    path("events/<int:event_id>/waitlist/", waitlist.rejoindre_liste),
    path("waitlist/<uuid:token>/", waitlist.invitation),
    path("registrations/<uuid:reference>/cancel/", waitlist.annuler_inscription),
    path("registrations/<uuid:reference>/lodging/", lodging.hebergement),
    path("org/events/<int:event_id>/waitlist/", waitlist.liste_attente_org),
    path("org/events/<int:event_id>/lodging.csv", lodging.hebergements_csv),
    path("org/events/<int:event_id>/rapport-final.pdf", reports.rapport_final_pdf),
    path("org/events/<int:event_id>/archive.zip", reports.archive_zip),
    path("org/events/<int:event_id>/actes.pdf", actes.livre_actes_pdf),
    path("org/events/<int:event_id>/depots/", actes.depots),
]
