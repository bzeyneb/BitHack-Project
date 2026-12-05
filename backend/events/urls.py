
from django.urls import path
from rest_framework.routers import DefaultRouter

from .public_views import PublicEventViewSet
from .committee_views import CommitteeMemberViewSet
from .invitation_views import CommitteeInvitationViewSet
from .external_invitation_views import ExternalInvitationViewSet

from .agenda_views import (
    public_agenda,
    internal_agenda,
    overlap_warnings,
)

from .views import (
    M1EventViewSet,
    N1ValidationViewSet,
    N4ValidationViewSet,
    N2ValidationViewSet,
    N3ValidationViewSet,
)

from .activation_views import (
    invitation_details,
    activate_external_account,
)

from .auth_views import (
    m1_csrf,
    m1_login,
    m1_me,
    m1_logout,
)

from .ev01_views import (
    ev01_config,
    calendar_warnings,
)

# NOUVEAU : Dossier documentaire
from .document_views import (
    event_documents,
    download_event_document,
    delete_event_document,
)


router = DefaultRouter()


# ==========================================
# CATALOGUE PUBLIC
# ==========================================

router.register(
    r"public/events",
    PublicEventViewSet,
    basename="m2-public-events"
)


# ==========================================
# GESTION DES MANIFESTATIONS
# ==========================================

router.register(
    r"events",
    M1EventViewSet,
    basename="m1-events"
)


# ==========================================
# EV-03 : CIRCUIT DE VALIDATION DYNAMIQUE
# ==========================================

# N1 - Département

router.register(
    r"n1/events",
    N1ValidationViewSet,
    basename="m1-n1-events"
)

# N4 - Laboratoire

router.register(
    r"n4/events",
    N4ValidationViewSet,
    basename="m1-n4-events"
)

# N2 - Faculté

router.register(
    r"n2/events",
    N2ValidationViewSet,
    basename="m1-n2-events"
)

# N3 - Rectorat

router.register(
    r"n3/events",
    N3ValidationViewSet,
    basename="m1-n3-events"
)


# ==========================================
# COMITE SCIENTIFIQUE
# ==========================================

router.register(
    r"events/(?P<event_id>\d+)/committee",
    CommitteeMemberViewSet,
    basename="m1-committee"
)

router.register(
    r"invitations",
    CommitteeInvitationViewSet,
    basename="m1-invitations"
)

router.register(
    r"events/(?P<event_id>\d+)/external-invitations",
    ExternalInvitationViewSet,
    basename="m1-external-invitations"
)


# ==========================================
# URL PATTERNS
# ==========================================

urlpatterns = [

    # ======================================
    # AUTHENTIFICATION
    # ======================================

    path("auth/csrf/", m1_csrf),
    path("auth/login/", m1_login),
    path("auth/me/", m1_me),
    path("auth/logout/", m1_logout),

    # ======================================
    # ACTIVATION DES COMPTES EXTERNES
    # ======================================

    path(
        "activation/<uuid:token>/",
        invitation_details,
        name="external-invitation-details"
    ),

    path(
        "activation/",
        activate_external_account,
        name="external-account-activation"
    ),

    # ======================================
    # EV-01 / EV-02
    # ======================================

    path(
        "ev01/config/",
        ev01_config
    ),

    path(
        "ev01/calendar/",
        calendar_warnings
    ),

    # ======================================
    # EV-04 : AGENDA CONSOLIDE
    # ======================================

    path(
        "agenda/",
        internal_agenda,
        name="m1-internal-agenda"
    ),

    path(
        "public/agenda/",
        public_agenda,
        name="m1-public-agenda"
    ),

    path(
        "agenda/conflicts/",
        overlap_warnings,
        name="m1-overlap-warnings"
    ),

    # ======================================
    # DOSSIER DOCUMENTAIRE
    # ======================================

    # GET : Liste des documents
    # POST : Upload PDF / DOC / DOCX

    path(
        "events/<int:event_id>/documents/",
        event_documents,
        name="m1-event-documents"
    ),

    # GET : Télécharger ou prévisualiser

    path(
        "events/<int:event_id>/documents/"
        "<int:document_id>/download/",
        download_event_document,
        name="m1-event-document-download"
    ),

    # DELETE : Supprimer un document

    path(
        "events/<int:event_id>/documents/"
        "<int:document_id>/delete/",
        delete_event_document,
        name="m1-event-document-delete"
    ),

] + router.urls
