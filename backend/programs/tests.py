from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone

from rest_framework.test import APIClient

from accounts.models import Institution
from events.models import Event, Theme
from registrations.models import Registration
from core.models import AuditLog, Notification

from programs.models import (
    ScientificSession,
    ScientificGuest,
    ProgramSettings,
)


User = get_user_model()


class ProgramWorkflowTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.organizer = User.objects.create_user(
            username="program_organizer",
            password="TestProgram123!",
        )

        group, _ = Group.objects.get_or_create(name="A2")
        self.organizer.groups.add(group)

        self.other_user = User.objects.create_user(
            username="other_program_user",
            password="TestProgram123!",
        )

        self.other_user.groups.add(group)

        self.institution = Institution.objects.create(
            name="Test University",
            type="UNIVERSITY",
        )

        self.start = timezone.now() + timedelta(days=30)

        self.event = Event.objects.create(
            title="Scientific Program Test",
            slug="scientific-program-test",
            event_type="NATIONAL_CONFERENCE",
            organizer=self.organizer,
            institution=self.institution,
            status="PUBLISHED",
            start_date=self.start,
            end_date=self.start + timedelta(days=2),
        )

        self.theme = Theme.objects.create(
            event=self.event,
            name="Artificial Intelligence",
        )

        self.client.force_authenticate(self.organizer)

        self.sessions_url = (
            f"/api/programs/events/{self.event.pk}/sessions/"
        )

        self.guests_url = (
            f"/api/programs/events/{self.event.pk}/guests/"
        )

        self.public_url = (
            f"/api/programs/public/{self.event.slug}/"
        )

    def session_payload(self, **changes):
        payload = {
            "title": "Artificial Intelligence Session",
            "theme": self.theme.pk,
            "session_type": "ORAL",
            "mode": "ONSITE",
            "start_at": self.start.isoformat(),
            "end_at": (
                self.start + timedelta(hours=2)
            ).isoformat(),
            "room": "Amphi A",
            "chair_name": "Scientific Chair",
        }

        payload.update(changes)

        return payload

    def create_session(self, **changes):
        response = self.client.post(
            self.sessions_url,
            self.session_payload(**changes),
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data,
        )

        return response.data["id"]

    def test_01_create_session(self):
        session_id = self.create_session()

        self.assertTrue(
            ScientificSession.objects.filter(
                pk=session_id
            ).exists()
        )

        self.assertTrue(
            AuditLog.objects.filter(
                event=self.event,
                details__operation="CREATE_SESSION",
            ).exists()
        )

    def test_02_room_conflict(self):
        self.create_session()

        response = self.client.post(
            self.sessions_url,
            self.session_payload(
                title="Conflicting Session",
                room="amphi a",
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ScientificSession.objects.count(), 1)

    def test_03_different_rooms_allowed(self):
        self.create_session()

        self.create_session(
            title="Parallel Session",
            room="Amphi B",
        )

        self.assertEqual(ScientificSession.objects.count(), 2)

    def test_04_adjacent_sessions_allowed(self):
        self.create_session()

        self.create_session(
            title="Next Session",
            start_at=(
                self.start + timedelta(hours=2)
            ).isoformat(),
            end_at=(
                self.start + timedelta(hours=3)
            ).isoformat(),
        )

        self.assertEqual(ScientificSession.objects.count(), 2)

    def test_05_invalid_dates(self):
        response = self.client.post(
            self.sessions_url,
            self.session_payload(
                end_at=self.start.isoformat(),
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_06_outside_event_dates(self):
        response = self.client.post(
            self.sessions_url,
            self.session_payload(
                start_at=(
                    self.start - timedelta(hours=1)
                ).isoformat(),
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_07_hybrid_requires_meeting_url(self):
        response = self.client.post(
            self.sessions_url,
            self.session_payload(
                mode="HYBRID",
                meeting_url="",
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_08_hybrid_session_allowed(self):
        self.create_session(
            mode="HYBRID",
            meeting_url="https://example.com/meeting",
        )

    def test_09_unauthorized_organizer(self):
        self.client.force_authenticate(self.other_user)

        response = self.client.post(
            self.sessions_url,
            self.session_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(ScientificSession.objects.count(), 0)

    def test_10_free_guest_registration(self):
        session_id = self.create_session()

        response = self.client.post(
            self.guests_url,
            {
                "session": session_id,
                "full_name": "Professor Test",
                "email": "guest@example.com",
                "affiliation": "External University",
                "talk_title": "Future of AI",
                "is_remote": False,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data,
        )

        guest = ScientificGuest.objects.get(
            email="guest@example.com"
        )

        self.assertEqual(guest.registration.amount, 0)

        self.assertEqual(
            guest.registration.payment_status,
            "PAID",
        )

        self.assertEqual(
            guest.registration.category.name,
            "GUEST",
        )

        self.assertEqual(
            Registration.objects.filter(
                event=self.event,
                email="guest@example.com",
            ).count(),
            1,
        )

    def test_11_duplicate_guest_rejected(self):
        session_id = self.create_session()

        payload = {
            "session": session_id,
            "full_name": "Professor Test",
            "email": "guest@example.com",
            "affiliation": "External University",
            "talk_title": "Future of AI",
            "is_remote": False,
        }

        first = self.client.post(
            self.guests_url,
            payload,
            format="json",
        )

        self.assertEqual(first.status_code, 201, first.data)

        second = self.client.post(
            self.guests_url,
            payload,
            format="json",
        )

        self.assertEqual(second.status_code, 400)
        self.assertEqual(ScientificGuest.objects.count(), 1)
        self.assertEqual(Registration.objects.count(), 1)

    def test_12_unpublished_program_private(self):
        self.create_session()

        self.client.force_authenticate(user=None)

        response = self.client.get(self.public_url)

        self.assertEqual(response.status_code, 404)

    def test_13_publish_program(self):
        self.create_session()

        response = self.client.post(
            f"/api/programs/events/{self.event.pk}/publish/",
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.assertTrue(
            ProgramSettings.objects.get(
                event=self.event
            ).is_published
        )

        self.client.force_authenticate(user=None)

        response = self.client.get(self.public_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["sessions"]), 1)

    def test_14_public_meeting_url_hidden(self):
        self.create_session(
            mode="HYBRID",
            meeting_url="https://example.com/private-meeting",
        )

        response = self.client.post(
            f"/api/programs/events/{self.event.pk}/publish/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.client.force_authenticate(user=None)

        response = self.client.get(self.public_url)

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            "meeting_url",
            response.data["sessions"][0],
        )

    def test_15_update_session_with_audit(self):
        session_id = self.create_session()

        response = self.client.patch(
            f"/api/programs/sessions/{session_id}/update/",
            {
                "room": "Amphi B",
                "reason": "Changement logistique",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        session = ScientificSession.objects.get(pk=session_id)

        self.assertEqual(session.room, "Amphi B")

        self.assertTrue(
            AuditLog.objects.filter(
                event=self.event,
                details__operation="UPDATE_SESSION",
                details__reason="Changement logistique",
            ).exists()
        )

    def test_16_update_requires_reason(self):
        session_id = self.create_session()

        response = self.client.patch(
            f"/api/programs/sessions/{session_id}/update/",
            {"room": "Amphi B"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_17_update_room_conflict(self):
        self.create_session()

        second_id = self.create_session(
            title="Second Session",
            room="Amphi B",
        )

        response = self.client.patch(
            f"/api/programs/sessions/{second_id}/update/",
            {
                "room": "Amphi A",
                "reason": "Test conflict",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_18_update_author_deadline(self):
        deadline = self.start - timedelta(days=10)

        response = self.client.patch(
            f"/api/programs/events/{self.event.pk}/settings/",
            {
                "author_registration_deadline": deadline.isoformat(),
                "reason": "Registration extension",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        settings = ProgramSettings.objects.get(
            event=self.event
        )

        self.assertEqual(
            settings.author_registration_deadline,
            deadline,
        )

from decimal import Decimal
from uuid import uuid4
from unittest.mock import patch

from submissions.models import Submission, SubmissionAuthor
from registrations.models import RegistrationCategory, Payment
from programs.models import SessionCommunication
from programs.withdrawal_service import (
    get_author_deadline,
    process_event_registration_deadline,
)


class ProgramCommunicationTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.organizer = User.objects.create_user(
            username="communication_organizer",
            password="TestProgram123!",
        )

        group, _ = Group.objects.get_or_create(name="A2")
        self.organizer.groups.add(group)

        self.author_user = User.objects.create_user(
            username="scientific_author",
            email="author@example.com",
            password="TestAuthor123!",
        )

        self.institution = Institution.objects.create(
            name="Scientific Test University",
            type="UNIVERSITY",
        )

        self.now = timezone.now()

        self.start = self.now + timedelta(days=20)

        self.deadline = self.start - timedelta(days=15)

        self.event = Event.objects.create(
            title="Communication Workflow Test",
            slug="communication-workflow-test",
            event_type="NATIONAL_CONFERENCE",
            organizer=self.organizer,
            institution=self.institution,
            status="PUBLISHED",
            start_date=self.start,
            end_date=self.start + timedelta(days=2),
        )

        self.theme = Theme.objects.create(
            event=self.event,
            name="Artificial Intelligence",
        )

        self.session = ScientificSession.objects.create(
            event=self.event,
            theme=self.theme,
            title="AI Oral Session",
            session_type="ORAL",
            mode="ONSITE",
            start_at=self.start,
            end_at=self.start + timedelta(hours=2),
            room="Amphi A",
        )

        self.category = RegistrationCategory.objects.create(
            event=self.event,
            name="PRESENTER",
            price=Decimal("2000.00"),
            is_active=True,
        )

        self.submission, self.author = self.make_submission(
            title="AI Research Paper"
        )

        self.client.force_authenticate(self.organizer)

    def make_submission(
        self,
        title,
        decision="ACCEPTED",
        accepted_format="ORAL",
        email="author@example.com",
    ):
        submission = Submission.objects.create(
            event=self.event,
            theme=self.theme,
            submitted_by=self.author_user,
            title=title,
            abstract="Scientific research about artificial intelligence.",
            keywords="AI, Research",
            language="EN",
            preferred_format="ORAL",
            accepted_format=accepted_format,
            original_file="tests/original.pdf",
            anonymous_file="tests/anonymous.pdf",
            status="DECIDED",
            decision=decision,
            decided_by=self.organizer,
            decided_at=self.now,
        )

        author = SubmissionAuthor.objects.create(
            submission=submission,
            full_name="Scientific Author",
            email=email,
            institution=self.institution,
            author_order=1,
        )

        return submission, author

    def add_communication(
        self,
        session=None,
        submission=None,
        author=None,
        **changes,
    ):
        session = session or self.session
        submission = submission or self.submission
        author = author or self.author

        payload = {
            "submission_id": submission.pk,
            "presenter_id": author.pk,
            "position": 1,
            "duration_minutes": 15,
            "presentation_mode": "ONSITE",
        }

        payload.update(changes)

        return self.client.post(
            f"/api/programs/sessions/{session.pk}/communications/",
            payload,
            format="json",
        )

    def create_paid_registration(
        self,
        confirmed_at=None,
        email="author@example.com",
    ):
        registration = Registration.objects.create(
            event=self.event,
            user=self.author_user,
            full_name="Scientific Author",
            email=email,
            institution=self.institution,
            category=self.category,
            amount=Decimal("2000.00"),
            payment_status="PAID",
        )

        Payment.objects.create(
            registration=registration,
            idempotency_key=uuid4(),
            amount=registration.amount,
            status="SUCCESS",
            confirmed_at=confirmed_at or self.now,
        )

        return registration

    def run_automation(self, at, dry_run=False):
        with patch(
            "programs.withdrawal_service.timezone.now",
            return_value=at,
        ):
            return process_event_registration_deadline(
                self.event.pk,
                dry_run=dry_run,
            )

    def test_01_accepted_communication_allowed(self):
        response = self.add_communication()

        self.assertEqual(
            response.status_code,
            201,
            response.data,
        )

        self.assertTrue(
            SessionCommunication.objects.filter(
                submission=self.submission,
                session=self.session,
            ).exists()
        )

    def test_02_rejected_communication_refused(self):
        self.submission.decision = "REJECTED"
        self.submission.accepted_format = None

        self.submission.save(
            update_fields=["decision", "accepted_format"]
        )

        response = self.add_communication()

        self.assertEqual(response.status_code, 400)

        self.assertEqual(
            SessionCommunication.objects.count(),
            0,
        )

    def test_03_duplicate_communication_refused(self):
        first = self.add_communication()

        self.assertEqual(first.status_code, 201, first.data)

        second = self.add_communication()

        self.assertEqual(second.status_code, 400)

        self.assertEqual(
            SessionCommunication.objects.count(),
            1,
        )

    def test_04_presenter_time_conflict(self):
        first = self.add_communication()

        self.assertEqual(first.status_code, 201, first.data)

        second_session = ScientificSession.objects.create(
            event=self.event,
            theme=self.theme,
            title="Parallel Session",
            session_type="ORAL",
            mode="ONSITE",
            start_at=self.start,
            end_at=self.start + timedelta(hours=1),
            room="Amphi B",
        )

        second_submission, second_author = self.make_submission(
            title="Second AI Research Paper"
        )

        response = self.add_communication(
            session=second_session,
            submission=second_submission,
            author=second_author,
        )

        self.assertEqual(response.status_code, 400)

    def test_05_session_duration_limit(self):
        response = self.add_communication(
            duration_minutes=180
        )

        self.assertEqual(response.status_code, 400)

    def test_06_default_deadline_j15(self):
        self.assertEqual(
            get_author_deadline(self.event),
            self.deadline,
        )

    def test_07_reminder_sent_once(self):
        first = self.run_automation(self.now)

        self.assertEqual(first["reminders"], 1)

        self.assertEqual(
            Notification.objects.filter(
                event=self.event,
                type="REMINDER",
            ).count(),
            2,
        )

        second = self.run_automation(self.now)

        self.assertEqual(second["reminders"], 0)

        self.submission.refresh_from_db()

        self.assertFalse(self.submission.is_withdrawn)

    def test_08_paid_author_maintains_communication(self):
        self.create_paid_registration()

        result = self.run_automation(
            self.deadline + timedelta(minutes=1)
        )

        self.assertEqual(result["maintained"], 1)
        self.assertEqual(result["withdrawn"], 0)

        self.submission.refresh_from_db()

        self.assertFalse(self.submission.is_withdrawn)

    def test_09_unpaid_communication_withdrawn(self):
        result = self.run_automation(
            self.deadline + timedelta(minutes=1)
        )

        self.assertEqual(result["withdrawn"], 1)

        self.submission.refresh_from_db()

        self.assertTrue(self.submission.is_withdrawn)
        self.assertEqual(self.submission.decision, "ACCEPTED")
        self.assertIsNotNone(self.submission.withdrawn_at)

        self.assertTrue(
            AuditLog.objects.filter(
                event=self.event,
                details__operation="AUTOMATIC_WITHDRAWAL",
            ).exists()
        )

        self.assertEqual(
            Notification.objects.filter(
                event=self.event,
                type="SUBMISSION",
            ).count(),
            2,
        )

        second = self.run_automation(
            self.deadline + timedelta(minutes=2)
        )

        self.assertEqual(second["withdrawn"], 0)

    def test_10_late_payment_does_not_prevent_withdrawal(self):
        self.create_paid_registration(
            confirmed_at=self.deadline + timedelta(hours=1)
        )

        result = self.run_automation(
            self.deadline + timedelta(hours=2)
        )

        self.assertEqual(result["withdrawn"], 1)

        self.submission.refresh_from_db()

        self.assertTrue(self.submission.is_withdrawn)

    def test_11_dry_run_does_not_change_database(self):
        result = self.run_automation(
            self.deadline + timedelta(minutes=1),
            dry_run=True,
        )

        self.assertEqual(result["withdrawn"], 1)

        self.submission.refresh_from_db()

        self.assertFalse(self.submission.is_withdrawn)

        self.assertFalse(
            AuditLog.objects.filter(
                event=self.event,
                details__operation="AUTOMATIC_WITHDRAWAL",
            ).exists()
        )

        self.assertEqual(
            Notification.objects.filter(
                event=self.event
            ).count(),
            0,
        )

    def test_12_withdrawn_communication_hidden_from_public(self):
        response = self.add_communication()

        self.assertEqual(response.status_code, 201, response.data)

        response = self.client.post(
            f"/api/programs/events/{self.event.pk}/publish/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)

        public_url = (
            f"/api/programs/public/{self.event.slug}/"
        )

        self.client.force_authenticate(user=None)

        before = self.client.get(public_url)

        self.assertEqual(before.status_code, 200)

        self.assertEqual(
            len(before.data["sessions"][0]["communications"]),
            1,
        )

        self.run_automation(
            self.deadline + timedelta(minutes=1)
        )

        after = self.client.get(public_url)

        self.assertEqual(after.status_code, 200)

        self.assertEqual(
            len(after.data["sessions"][0]["communications"]),
            0,
        )
