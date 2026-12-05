import io
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail, signing
from payments_api.online import SALT
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from documents.models import Attendance
from events.models import Event
from programs.models import ScientificGuest, ScientificSession
from registrations.models import Registration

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
class PartialRequirementTests(APITestCase):

    def setUp(self):
        cache.clear()
        call_command("seed_demo", "--publier-conference", stdout=io.StringIO())
        self.event = Event.objects.get(slug="kit-conference-internationale-ia")

    def login(self, name):
        self.client.force_authenticate(User.objects.get(username=name))

    def test_online_connection_counts_as_attendance(self):
        category = self.event.registration_categories.get(name="STUDENT")
        reference = self.client.post(
            f"/api/payments/events/{self.event.pk}/register/",
            {"full_name": "En Ligne", "email": "enligne@example.com",
             "category_id": category.pk, "consent": True,
             "attendance_mode": "ONLINE"}, format="json",
        ).json()["reference"]
        with self.captureOnCommitCallbacks(execute=True):
            paid = self.client.post(
                f"/api/payments/registrations/{reference}/pay/",
                {"outcome": "success"}, format="json",
            ).json()
        path = "/api/payments/join/" + paid["join_url"].split("/join/")[1]
        # Le jeton est horodate : on compare son contenu, pas le texte.
        sent = mail.outbox[-1].body.split("/api/payments/join/")[1].split("/")[0]
        self.assertEqual(signing.loads(sent, salt=SALT), reference)
        self.assertEqual(self.client.post(path).status_code, 403)
        call_command("demo_phase", "pendant", stdout=io.StringIO())
        self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(Attendance.objects.count(), 0)
        self.assertEqual(self.client.post(path).status_code, 200)
        self.assertEqual(self.client.post(path).status_code, 200)
        self.assertEqual(
            Attendance.objects.get().registration,
            Registration.objects.get(reference=reference),
        )
        self.assertEqual(
            self.client.post("/api/payments/join/faux/").status_code, 404)

    def test_remote_guest_receives_the_session_link(self):
        session = ScientificSession.objects.create(
            event=self.event, title="Distante", mode="ONLINE",
            meeting_url="https://meet.example.com/abc",
            start_at=self.event.start_date,
            end_at=self.event.start_date + timedelta(hours=1),
        )
        with self.captureOnCommitCallbacks(execute=True):
            ScientificGuest.objects.create(
                event=self.event, session=session, full_name="Invitée",
                email="invitee@example.com", affiliation="X",
                talk_title="T", is_remote=True,
            )
        self.assertIn("https://meet.example.com/abc", mail.outbox[-1].body)

    def test_president_reminds_once_per_hour(self):
        item = self.event.submissions.get(title__startswith="Chiffrement")
        url = f"/api/committee/submissions/{item.pk}/remind/"
        self.login("president")
        self.assertEqual(self.client.post(url).json()["sent"], 2)
        self.assertEqual(self.client.post(url).json()["sent"], 0)
        self.login("etudiant")
        self.assertIn(self.client.post(url).status_code, (403, 404))

    def test_organizer_publishes_the_call(self):
        url = f"/api/m1/events/{self.event.pk}/call/"
        self.login("dir.labo")
        data = self.client.get(url).json()
        data["submission_deadline"] = (timezone.now() + timedelta(days=5)).isoformat()
        data["themes"] = data["themes"] + ["Nouveau thème"]
        self.assertEqual(self.client.put(url, data, format="json").status_code, 400)
        data["reason"] = "Prolongation"
        response = self.client.put(url, data, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("Nouveau thème", response.json()["themes"])
        data["notification_date"] = data["submission_start"]
        self.assertEqual(self.client.put(url, data, format="json").status_code, 400)
        self.login("enseignant")
        self.assertEqual(self.client.get(url).status_code, 404)
