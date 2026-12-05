import io

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APITestCase

from core.models import Notification

from .models import Event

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
class CircuitTests(APITestCase):

    def setUp(self):
        call_command("seed_demo", stdout=io.StringIO())

    def event(self, key):
        return Event.objects.get(slug__startswith=f"kit-{key}")

    def act(self, username, url, body=None):
        self.client.force_authenticate(User.objects.get(username=username))
        return self.client.post(url, body or {}, format="json")

    def submit(self, username, event):
        return self.act(username, f"/api/m1/events/{event.pk}/submit/")

    def decide(self, username, level, event, **body):
        body.setdefault("decision", "APPROVED")
        body.setdefault("comment", "Avis favorable")
        body.setdefault("allocated_resources", "Aucune")
        return self.act(username, f"/api/m1/{level}/events/{event.pk}/decision/", body)

    def test_late_international_conference_is_refused(self):
        event = self.event("conference-internationale-tardive")
        response = self.submit("dir.labo", event)
        self.assertEqual(response.status_code, 400)
        self.assertIn("RG-14", response.json()["start_date"])
        event.refresh_from_db()
        self.assertEqual(event.status, "DRAFT")

    def test_study_day_stops_at_the_dean(self):
        event = self.event("journee-etude")
        self.assertEqual(self.submit("enseignant", event).status_code, 200)
        event.refresh_from_db()
        self.assertEqual(event.status, "PENDING_N1")
        self.assertTrue(Notification.objects.filter(user__username="chef.dept").exists())
        self.assertEqual(self.decide("chef.dept", "n1", event).status_code, 200)
        self.assertEqual(self.decide("doyen", "n2", event).status_code, 400)
        response = self.decide("doyen", "n2", event, allocated_budget="50000", budget_code="FT-01")
        self.assertEqual(response.status_code, 200)
        event.refresh_from_db()
        self.assertEqual((event.status, event.budget_code), ("PUBLISHED", "FT-01"))

    def test_international_conference_reaches_the_rectorate(self):
        event = self.event("conference-internationale-ia")
        self.submit("dir.labo", event)
        event.refresh_from_db()
        self.assertEqual(event.status, "PENDING_N2")
        self.assertEqual(self.decide("doyen", "n2", event).status_code, 200)
        event.refresh_from_db()
        self.assertEqual(event.status, "PENDING_N3")
        self.decide("rectorat", "n3", event, allocated_budget="700000", budget_code="R-01")
        event.refresh_from_db()
        self.assertEqual((event.status, event.budget_code), ("PUBLISHED", "R-01"))

    def test_refusal_needs_a_reason_and_returns_the_file(self):
        event = self.event("journee-etude")
        self.submit("enseignant", event)
        self.assertEqual(
            self.decide("chef.dept", "n1", event, decision="REJECTED", comment="").status_code, 400)
        self.decide("chef.dept", "n1", event, decision="REJECTED", comment="Dossier incomplet")
        event.refresh_from_db()
        self.assertEqual(event.status, "DRAFT")

    def test_type_outside_the_list_is_refused(self):
        event = self.event("journee-etude")
        Event.objects.filter(pk=event.pk).update(event_type="OTHER")
        self.assertEqual(self.submit("enseignant", event).status_code, 400)

    def test_overlap_is_reported_internally_only(self):
        response = self.submit("dir.labo", self.event("conference-internationale-ia"))
        self.assertTrue(any("RG-15" in text for text in response.json()["warnings"]))
        items = self.client.get("/api/m1/agenda/").json()["events"]
        self.assertTrue(any(item["warnings"] for item in items))
        self.client.force_authenticate(None)
        public = self.client.get("/api/m1/agenda/").json()
        self.assertEqual(public["events"], [])
