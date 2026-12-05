import io
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from events.models import Event
from payments_api.permissions import IsATS
from programs.models import ScientificSession, SessionCommunication

from .models import Attendance, Attestation, Document

User = get_user_model()


@override_settings(
    DEBUG=True,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class AttestationTests(APITestCase):

    def setUp(self):
        call_command("seed_demo", "--publier-conference", stdout=io.StringIO())
        self.event = Event.objects.get(slug="kit-conference-internationale-ia")
        self.organizer = User.objects.get(username="dir.labo")

    def issue(self, user):
        self.client.force_authenticate(user)
        return self.client.post(f"/api/attestations/events/{self.event.pk}/issue/")

    def finish_event(self):
        call_command("demo_phase", "termine", stdout=io.StringIO())
        self.event.refresh_from_db()
        session = ScientificSession.objects.create(
            event=self.event, title="Session", room="Salle 1",
            start_at=self.event.start_date,
            end_at=self.event.start_date + timedelta(hours=2),
        )
        submission = self.event.submissions.get(title__startswith="Traitement")
        SessionCommunication.objects.create(
            session=session, submission=submission,
            presenter=submission.authors.first(),
        )
        present = self.event.registrations.filter(
            payment_status="PAID", category__name="STUDENT"
        ).first()
        Attendance.objects.create(registration=present, checked_by=self.organizer)
        return present

    def test_refused_before_the_end_and_for_others(self):
        self.assertEqual(self.issue(self.organizer).status_code, 400)
        self.assertEqual(
            self.issue(User.objects.get(username="etudiant")).status_code, 403
        )

    def test_issue_verify_and_no_certificate_for_absent(self):
        present = self.finish_event()
        with self.captureOnCommitCallbacks(execute=True):
            response = self.issue(self.organizer)
        created = response.json()["created"]
        self.assertEqual(created["participation"], 1)
        self.assertEqual(created["communication"], 1)
        self.assertGreaterEqual(created["evaluator"], 1)
        self.assertEqual(
            list(Document.objects.values_list("registration_id", flat=True)),
            [present.pk],
        )
        self.assertFalse(
            Attestation.objects.filter(email="eval.interne@example.com").exists()
        )
        self.assertIn(present.email, [m.to[0] for m in mail.outbox])
        again = self.issue(self.organizer).json()["created"]
        self.assertEqual(sum(again.values()), 0)

        self.client.force_authenticate(None)
        for item in Attestation.objects.all():
            code = item.verification_code
            check = self.client.get(f"/api/payments/certificates/{code}/verify/")
            self.assertTrue(check.json()["valid"])
            document = self.client.get(f"/api/attestations/{code}/pdf/")
            self.assertTrue(document.content.startswith(b"%PDF"))
        unknown = self.client.get(
            f"/api/payments/certificates/{uuid.uuid4()}/verify/"
        )
        self.assertEqual(unknown.status_code, 404)

        self.client.force_authenticate(User.objects.get(username="auteur.externe"))
        kinds = [
            item["kind"]
            for item in self.client.get("/api/attestations/mine/").json()["results"]
        ]
        self.assertEqual(kinds, ["Communication"])

    def test_seed_ats_account_may_check_in(self):
        with patch.dict(
            "os.environ",
            {"ATS_USERNAME": "ats.test", "ATS_PASSWORD": uuid.uuid4().hex},
        ):
            call_command("seed_ats", stdout=io.StringIO())
        user = User.objects.get(username="ats.test")
        self.assertTrue(user.groups.filter(name="A3").exists())
        self.assertIsNotNone(user.profile.institution)
        self.assertTrue(IsATS().has_permission(type("R", (), {"user": user}), None))
