
from django.conf import settings
from django.contrib import admin
from django.urls import path, include

from accounts.registration import register_external
from events import rooms

urlpatterns = [
    path("admin/", admin.site.urls),

    # M5 : centre de notifications
    path("api/notifications/", include("core.urls")),

    # R13 : mock REST de reservation des salles
    path("api/r13/rooms/", rooms.r13_rooms, name="r13-rooms"),
    path("api/r13/rooms/<int:room_id>/availability/", rooms.r13_availability, name="r13-availability"),

    # Comptes externes
    path("api/accounts/register/", register_external, name="external-register"),

    # M6 : attestations
    path("api/attestations/", include("documents.urls")),

    # M7 : tableaux de bord
    path("api/dashboards/", include("core.dashboard_urls")),

    # API principale
    path("api/", include("api.urls")),

    # M1 / M2 : Gestion et portail des événements
    path("api/m1/", include("events.urls")),

    # M3 : Communications scientifiques
    path("api/", include("submissions.urls")),

    # M4 / M5 : Inscriptions, paiements et documents
    path("api/payments/", include("payments_api.urls")),

    # M3 V2 - Scientific program
    path("api/programs/", include("programs.urls")),
]

# Authentification DRF pour les tests locaux
if settings.DEBUG:
    urlpatterns += [
        path("api-auth/", include("rest_framework.urls")),
    ]
