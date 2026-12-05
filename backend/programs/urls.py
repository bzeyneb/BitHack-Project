from django.urls import path

from . import editions
from .views import (
    OrganizerProgramEventsView,
    EventSessionsView,
    SessionDetailView,
    EligibleSubmissionsView,
    SessionCommunicationsView,
    EventGuestsView,
    SessionUpdateView,
    ProgramConfigurationView,
    PublishProgramView,
    PublicProgramView,
)


app_name = "programs"


urlpatterns = [
    path("public/<slug:slug>/programme.pdf", editions.program_pdf, name="program-pdf"),
    path("public/<slug:slug>/resumes.pdf", editions.abstracts_pdf, name="abstracts-pdf"),
    path("events/<int:event_id>/participants.pdf", editions.participants_pdf, name="participants-pdf"),
    path("events/<int:event_id>/emargement.pdf", editions.attendance_sheets_pdf, name="attendance-pdf"),
    path(
        "events/",
        OrganizerProgramEventsView.as_view(),
        name="organizer-events",
    ),
    path(
        "events/<int:event_id>/sessions/",
        EventSessionsView.as_view(),
        name="event-sessions",
    ),
    path(
        "events/<int:event_id>/eligible-submissions/",
        EligibleSubmissionsView.as_view(),
        name="eligible-submissions",
    ),
    path(
        "sessions/<int:session_id>/",
        SessionDetailView.as_view(),
        name="session-detail",
    ),
    path(
        "sessions/<int:session_id>/communications/",
        SessionCommunicationsView.as_view(),
        name="session-communications",
    ),
    path(
        "events/<int:event_id>/guests/",
        EventGuestsView.as_view(),
        name="event-guests",
    ),
    path(
        "sessions/<int:session_id>/update/",
        SessionUpdateView.as_view(),
        name="session-update",
    ),
    path(
        "events/<int:event_id>/settings/",
        ProgramConfigurationView.as_view(),
        name="program-settings",
    ),
    path(
        "events/<int:event_id>/publish/",
        PublishProgramView.as_view(),
        name="publish-program",
    ),
    path(
        "public/<slug:slug>/",
        PublicProgramView.as_view(),
        name="public-program",
    ),
]
