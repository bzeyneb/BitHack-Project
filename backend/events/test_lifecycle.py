import io
import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from registrations.models import Registration

from .models import Event


@override_settings(
    DEBUG=True,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class LifecycleTests(APITestCase):

    def setUp(self):
        call_command("seed_demo", stdout=io.StringIO())
        self.event = Event.objects.get(slug__startswith="kit-conference-internationale-ia")
        start = timezone.now() + timedelta(days=60)
        Event.objects.filter(pk=self.event.pk).update(
            status="PUBLISHED", published_at=timezone.now(), room=None,
            format="HYBRID", start_date=start, end_date=start + timedelta(days=2),
        )
        self.event.refresh_from_db()
        self.base = f"/api/m1/events/{self.event.pk}"

    def register(self, **extra):
        return self.client.post(
            f"/api/payments/events/{self.event.pk}/register/",
            json.dumps({
                "full_name": "Repas Test", "email": "repas@example.org",
                "category_id": self.event.registration_categories.get(name="STUDENT").pk,
                "consent": True, **extra,
            }),
            content_type="application/json",
        )

    def test_needs_are_collected_and_reserved_to_the_organisation(self):
        self.assertEqual(self.register(diet="PIZZA").status_code, 400)
        response = self.register(diet="VEGETARIAN", special_needs="Accès fauteuil")
        self.assertEqual(response.status_code, 201, response.content)
        Registration.objects.filter(email="repas@example.org").update(payment_status="PAID")
        self.assertEqual(self.client.get(f"{self.base}/needs/").status_code, 403)
        self.client.force_authenticate(get_user_model().objects.get(username="etudiant"))
        self.assertEqual(self.client.get(f"{self.base}/needs/").status_code, 403)
        self.client.force_authenticate(self.event.organizer)
        data = self.client.get(f"{self.base}/needs/").data
        diets = {d["label"]: d["count"] for d in data["diets"]}
        self.assertEqual(diets["Végétarien"], 1)
        self.assertEqual(data["special_needs"][0]["need"], "Accès fauteuil")

    def test_postpone_moves_dates_then_cancel_closes_registration(self):
        reference = self.register().json()["reference"]
        url = f"{self.base}/change/"
        self.assertEqual(
            self.client.post(url, {"action": "CANCEL", "reason": "x"}).status_code, 403
        )
        self.client.force_authenticate(self.event.organizer)
        new_start = self.event.start_date + timedelta(days=10)
        response = self.client.post(url, {
            "action": "POSTPONE", "reason": "Grève", "start_date": new_start.isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.event.refresh_from_db()
        self.assertEqual(self.event.end_date - self.event.start_date, timedelta(days=2))
        self.assertEqual(self.event.start_date, new_start)
        response = self.client.post(url, {"action": "CANCEL", "reason": "Budget"})
        self.assertEqual(response.data["status"], "CANCELLED")
        self.client.force_authenticate(None)
        self.assertNotEqual(self.register(email="x@example.org").status_code, 201)
        self.assertEqual(
            self.client.post(f"/api/payments/registrations/{reference}/checkout/").status_code, 409
        )

    def test_new_edition_is_a_draft_copy_without_participants(self):
        self.client.force_authenticate(self.event.organizer)
        start = self.event.start_date + timedelta(days=365)
        response = self.client.post(f"{self.base}/new-edition/", {
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(days=2)).isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        copy = Event.objects.get(pk=response.data["id"])
        self.assertEqual(copy.status, "DRAFT")
        self.assertEqual(copy.themes.count(), self.event.themes.count())
        self.assertEqual(
            copy.registration_categories.count(),
            self.event.registration_categories.count(),
        )
        self.assertEqual(copy.registrations.count(), 0)
