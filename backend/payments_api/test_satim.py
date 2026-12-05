import io
import uuid

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings

from events.models import Event
from registrations.models import Registration

from .satim import sign


@override_settings(
    DEBUG=True,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class SatimTests(TestCase):

    def setUp(self):
        cache.clear()
        call_command("seed_demo", "--publier-conference", stdout=io.StringIO())
        event = Event.objects.get(slug="kit-conference-internationale-ia")
        self.registration = Registration.objects.filter(
            event=event, payment_status="PENDING"
        ).first()
        self.base = f"/api/payments/registrations/{self.registration.reference}"

    def test_refusal_then_success_without_duplicate(self):
        url = self.client.post(f"{self.base}/checkout/").json()["payment_url"]
        page = self.client.post(url, {"card": "4000 0000 0000 0002"})
        self.assertContains(page, "Paiement refusé")
        self.registration.refresh_from_db()
        self.assertEqual(self.registration.payment_status, "PENDING")
        url = self.client.post(f"{self.base}/checkout/").json()["payment_url"]
        for _ in range(2):
            page = self.client.post(url, {"card": "4111111111111111"})
        self.assertContains(page, "Paiement accepté")
        self.assertEqual(
            list(self.registration.payments.order_by("created_at")
                 .values_list("status", flat=True)),
            ["FAILED", "SUCCESS"],
        )
        self.assertEqual(self.client.post(f"{self.base}/checkout/").status_code, 409)

    def test_webhook_is_signed_and_idempotent(self):
        order = str(uuid.uuid4())
        reference = str(self.registration.reference)
        body = {"order": order, "reference": reference, "status": "SUCCESS"}

        def send(signature):
            return self.client.post(
                "/api/payments/webhook/", {**body, "signature": signature},
                content_type="application/json",
            )

        self.assertEqual(send("faux").status_code, 403)
        good = sign(order, reference, "SUCCESS")
        self.assertFalse(send(good).json()["duplicate"])
        self.assertTrue(send(good).json()["duplicate"])
        self.assertEqual(self.registration.payments.count(), 1)
