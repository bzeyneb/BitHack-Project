import io
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import Institution
from events.models import CalendarPeriod, Event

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
class ProposalTests(APITestCase):

    def setUp(self):
        call_command("seed_demo", stdout=io.StringIO())
        self.client.force_authenticate(User.objects.get(username="enseignant"))
        self.start = timezone.now() + timedelta(days=200)
        CalendarPeriod.objects.create(
            kind="EXAMS", label="Examens test",
            start_date=self.start.date(), end_date=self.start.date(),
        )

    def propose(self, **changes):
        body = {
            "title": "Proposition", "event_type": "SEMINAR", "format": "HYBRID",
            "objectives": "x", "location": "x",
            "start_date": self.start.isoformat(),
            "end_date": (self.start + timedelta(hours=3)).isoformat(),
            "budget_lines": [
                {"label": "Transport", "amount": "1000"},
                {"label": "Restauration", "amount": "500"},
            ],
            **changes,
        }
        return self.client.post("/api/m1/events/", body, format="json")

    def test_draft_with_format_budget_lines_and_calendar_warning(self):
        response = self.propose()
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual((data["status"], data["format"]), ("DRAFT", "HYBRID"))
        self.assertEqual(float(data["estimated_budget"]), 1500)
        self.assertTrue(any("RG-03" in text for text in data["warnings"]))

    def test_entity_must_belong_to_the_profile_chain(self):
        faculty = Institution.objects.get(name="Faculté de Technologie")
        response = self.propose(entity=faculty.pk)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Event.objects.get(pk=response.json()["id"]).institution, faculty)
        other = Institution.objects.get(name="Faculté de Droit")
        self.assertEqual(self.propose(entity=other.pk).status_code, 400)

    def test_negative_budget_line_is_refused(self):
        response = self.propose(budget_lines=[{"label": "Transport", "amount": "-1"}])
        self.assertEqual(response.status_code, 400)
