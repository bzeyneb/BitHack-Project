
from django.urls import path
from . import archivage, cancellation, hebergement, online, satim, views, visa, waitlist

urlpatterns = [
    # M4 : Inscriptions et paiements
    path("registrations/<uuid:reference>/checkout/", satim.checkout, name="satim-checkout"),
    path("satim/<str:token>/", satim.gateway, name="satim-gateway"),
    path("webhook/", satim.webhook, name="satim-webhook"),
    path("join/<str:token>/", online.join, name="online-join"),
    path("events/<int:event_id>/categories/", views.categories),
    path("events/<int:event_id>/register/", views.register),
    path("events/<int:event_id>/availability/", views.availability),
    path("events/<int:event_id>/waitlist/", waitlist.join_waitlist),
    path("registrations/<uuid:reference>/visa-letter/", visa.visa_letter),
    path("registrations/<uuid:reference>/pay/", views.pay),
    path("registrations/<uuid:reference>/receipt/", views.receipt),
    path("registrations/<uuid:reference>/verify/", views.verify),
    path("registrations/<uuid:reference>/badge/", views.badge),
    path("registrations/<uuid:reference>/status/", cancellation.status),
    path("registrations/<uuid:reference>/cancel/", cancellation.cancel),
    path("registrations/<uuid:reference>/lodging/", hebergement.hebergement),

    # M6 : Editions de cloture
    path("events/<int:event_id>/livre-actes.pdf", archivage.livre_actes),
    path("events/<int:event_id>/rapport-final.pdf", archivage.rapport_final),
    path("events/<int:event_id>/archive.zip", archivage.archive_zip),
    path("events/<int:event_id>/depots/", archivage.depots),
    path("events/<int:event_id>/hebergements/", hebergement.hebergements),
    path("events/<int:event_id>/hebergements/<int:pk>/", hebergement.hebergement_supprimer),
    path("events/<int:event_id>/hebergements.csv", hebergement.hebergements_csv),

    # M5 : Pointage et attestations
    path("registrations/<uuid:reference>/check-in/", views.check_in),
    path("registrations/<uuid:reference>/certificate/", views.certificate),
    path("certificates/<uuid:code>/verify/", views.verify_certificate),

    # Espace ATS - Authentification globale
    path("ats/events/", views.ats_events),
    path("ats/events/<int:event_id>/registrations/", views.ats_registrations),
    path("ats/events/<int:event_id>/export/", views.ats_export_csv),
]
