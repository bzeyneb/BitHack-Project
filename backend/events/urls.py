from .public_views import PublicEventViewSet

from django.urls import path
from .agenda import agenda, event_types, proposal_options
from . import organisation, rooms
from .call import call_settings
from .tariffs import tariffs
from .documents import document, documents
from .lifecycle import change, new_edition
from payments_api.needs import needs
from payments_api.waitlist import organizer_waitlist
from .views import N1ValidationViewSet
from rest_framework.routers import DefaultRouter
from .committee_views import CommitteeMemberViewSet
from .invitation_views import CommitteeInvitationViewSet
from .external_invitation_views import ExternalInvitationViewSet
from .views import (
    M1EventViewSet,
    N2ValidationViewSet,
    N3ValidationViewSet
)
from .activation_views import (
    invitation_details,
    activate_external_account
)
from .auth_views import (
    m1_csrf,
    m1_login,
    m1_me,
    m1_logout
)

router = DefaultRouter()
router.register(r"public/events", PublicEventViewSet, basename="m2-public-events")

router.register(
    r"events",
    M1EventViewSet,
    basename="m1-events"
)

router.register(
    r"n2/events",
    N2ValidationViewSet,
    basename="m1-n2-events"
)

router.register(
    r"n3/events",
    N3ValidationViewSet,
    basename="m1-n3-events"
)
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
router.register(
    r"n1/events",
    N1ValidationViewSet,
    basename="m1-n1-events"
)

urlpatterns = [
    path("events/<int:event_id>/call/", call_settings, name="m1-call"),
    path("organisation/events/", organisation.my_events, name="m1-organisation-events"),
    path("events/<int:event_id>/organisation/", organisation.members, name="m1-organisation"),
    path("events/<int:event_id>/organisation/<int:member_id>/", organisation.remove, name="m1-organisation-remove"),
    path("events/<int:event_id>/payments/", organisation.payments, name="m1-payments"),
    path("proposal-options/", proposal_options, name="m1-proposal-options"),
    path("rooms/", rooms.rooms, name="m1-rooms"),
    path("events/<int:event_id>/tariffs/", tariffs, name="m1-tariffs"),
    path("events/<int:event_id>/waitlist/", organizer_waitlist, name="m1-waitlist"),
    path("events/<int:event_id>/change/", change, name="m1-change"),
    path("events/<int:event_id>/new-edition/", new_edition, name="m1-new-edition"),
    path("events/<int:event_id>/needs/", needs, name="m1-needs"),
    path("events/<int:event_id>/documents/", documents, name="m1-documents"),
    path("events/<int:event_id>/documents/<int:document_id>/", document, name="m1-document"),
    path("agenda/", agenda, name="m1-agenda"),
    path("event-types/", event_types, name="m1-event-types"),
    path("auth/csrf/", m1_csrf),
    path("auth/login/", m1_login),
    path("auth/me/", m1_me),
    path("auth/logout/", m1_logout),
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
] + router.urls
