import io
import json
from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from pypdf import PdfReader
from rest_framework.test import APIClient

from events.models import Event
from registrations.models import Registration, WaitingEntry

from .models import EventCapacity


@override_settings(
    DEBUG=True,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class BonusTests(TestCase):

    def setUp(self):
        call_command("seed_demo", stdout=io.StringIO())
        self.event = Event.objects.get(slug__startswith="kit-conference-internationale-ia")
        Event.objects.filter(pk=self.event.pk).update(
            status="PUBLISHED",
            start_date=timezone.now() + timedelta(days=30),
            end_date=timezone.now() + timedelta(days=32),
        )
        self.category = self.event.registration_categories.get(name="STUDENT")
        taken = self.event.registrations.filter(attendance_mode="ONSITE").count()
        EventCapacity.objects.update_or_create(
            event=self.event, defaults={"onsite_capacity": taken}
        )
        self.taken = taken
        self.client = APIClient()

    def join(self, email="attente@example.org"):
        return self.client.post(
            f"/api/payments/events/{self.event.pk}/waitlist/",
            json.dumps({
                "full_name": "Sidi Attente", "email": email,
                "category_id": self.category.pk, "consent": True,
            }),
            content_type="application/json",
        )

    def test_waiting_list_then_promotion_when_capacity_grows(self):
        self.assertEqual(self.join().json(), {"position": 1})
        self.assertEqual(self.join().status_code, 409)
        url = f"/api/m1/events/{self.event.pk}/waitlist/"
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_authenticate(self.event.organizer)
        self.assertEqual(
            self.client.put(url, {"onsite_capacity": 0, "reason": "x"}).status_code, 400
        )
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.put(
                url, {"onsite_capacity": self.taken + 1, "reason": "Grande salle"}
            )
        self.assertEqual(response.data["promoted"], 1)
        registration = Registration.objects.get(email="attente@example.org")
        self.assertEqual(registration.payment_status, "PENDING")
        self.assertEqual(WaitingEntry.objects.get().status, "PROMOTED")
        self.assertIn(str(registration.reference), mail.outbox[-1].body)

    def test_waiting_list_is_refused_while_places_remain(self):
        EventCapacity.objects.filter(event=self.event).update(
            onsite_capacity=self.taken + 5
        )
        self.assertEqual(self.join().status_code, 409)

    def test_visa_letter_requires_a_paid_registration(self):
        registration = self.event.registrations.filter(payment_status="PAID").first()
        url = f"/api/payments/registrations/{registration.reference}/visa-letter/"
        content = self.client.get(url).content
        pages = PdfReader(io.BytesIO(content)).pages
        self.assertEqual(len(pages), 1)
        text = pages[0].extract_text()
        self.assertIn("visa", text)
        self.assertIn(registration.full_name, " ".join(text.split()))
        Registration.objects.filter(pk=registration.pk).update(payment_status="PENDING")
        self.assertEqual(self.client.get(url).status_code, 403)
