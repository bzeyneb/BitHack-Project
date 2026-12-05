
from django.urls import path
from . import views

urlpatterns = [
    # M4 : Inscriptions et paiements
    path("events/<int:event_id>/categories/", views.categories),
    path("events/<int:event_id>/register/", views.register),
    path("events/<int:event_id>/availability/", views.availability),
    path("registrations/<uuid:reference>/pay/", views.pay),
    path("registrations/<uuid:reference>/receipt/", views.receipt),
    path("registrations/<uuid:reference>/verify/", views.verify),
    path("registrations/<uuid:reference>/badge/", views.badge),

    # M5 : Pointage et attestations
    path("registrations/<uuid:reference>/check-in/", views.check_in),
    path("registrations/<uuid:reference>/certificate/", views.certificate),
    path("certificates/<uuid:code>/verify/", views.verify_certificate),

    # Espace ATS - Authentification globale
    path("ats/events/", views.ats_events),
    path("ats/events/<int:event_id>/registrations/", views.ats_registrations),
    path("ats/events/<int:event_id>/export/", views.ats_export_csv),
]
