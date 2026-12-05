import io
import json
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from documents.models import Attendance
from events.models import Event
from registrations.models import Registration, WaitingEntry

from .models import Cancellation, EventCapacity
from .views import remaining_onsite


@override_settings(
    DEBUG=True,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class AnnulationTests(TestCase):
    def setUp(self):
        call_command("seed_demo", stdout=io.StringIO())
        self.event = Event.objects.get(
            slug__startswith="kit-conference-internationale-ia")
        Event.objects.filter(pk=self.event.pk).update(
            status="PUBLISHED",
            start_date=timezone.now() + timedelta(days=30),
            end_date=timezone.now() + timedelta(days=32),
        )
        self.event.refresh_from_db()
        self.category = self.event.registration_categories.get(name="STUDENT")
        self.client = APIClient()

    def inscrire(self, email="annul@example.org", payer=True, mode="ONSITE"):
        r = self.client.post(
            f"/api/payments/events/{self.event.pk}/register/",
            json.dumps({
                "full_name": "Walid Test", "email": email,
                "category_id": self.category.pk, "attendance_mode": mode,
                "consent": True,
            }),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201, r.content)
        reference = r.json()["reference"]
        if payer:
            p = self.client.post(
                f"/api/payments/registrations/{reference}/pay/",
                json.dumps({"outcome": "success"}),
                content_type="application/json",
            )
            self.assertEqual(p.status_code, 200)
        return reference

    def url(self, reference, action):
        return f"/api/payments/registrations/{reference}/{action}/"

    def test_statut_inscription(self):
        ref = self.inscrire()
        donnees = self.client.get(self.url(ref, "status")).json()
        self.assertEqual(donnees["payment_status"], "PAID")
        self.assertTrue(donnees["can_cancel"])
        self.assertFalse(donnees["cancelled"])
        self.assertEqual(
            self.client.get(
                "/api/payments/registrations/"
                "00000000-0000-4000-8000-000000000000/status/"
            ).status_code,
            404,
        )

    def test_annulation_payee_rembourse_et_invalide_les_documents(self):
        ref = self.inscrire()
        self.assertEqual(self.client.get(
            self.url(ref, "badge")).status_code, 200)
        reponse = self.client.post(self.url(ref, "cancel"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse.json()["refund_amount"], str(self.category.price))
        reg = Registration.objects.get(reference=ref)
        self.assertEqual(reg.payment_status, "FAILED")
        self.assertTrue(Cancellation.objects.get(registration=reg).was_paid)
        self.assertEqual(self.client.get(
            self.url(ref, "badge")).status_code, 403)
        self.assertFalse(self.client.get(
            self.url(ref, "verify")).json()["valid"])
        donnees = self.client.get(self.url(ref, "status")).json()
        self.assertTrue(donnees["cancelled"])
        self.assertEqual(donnees["refund_amount"], str(self.category.price))

    def test_annulation_impayee_sans_remboursement_et_paiement_refuse(self):
        ref = self.inscrire(payer=False)
        reponse = self.client.post(self.url(ref, "cancel")).json()
        self.assertIsNone(reponse["refund_amount"])
        pay = self.client.post(
            self.url(ref, "pay"), json.dumps({"outcome": "success"}),
            content_type="application/json",
        )
        self.assertEqual(pay.status_code, 409)
        self.assertEqual(self.client.post(
            self.url(ref, "checkout")).status_code, 409)

    def test_double_annulation_refusee(self):
        ref = self.inscrire()
        self.assertEqual(self.client.post(
            self.url(ref, "cancel")).status_code, 200)
        self.assertEqual(self.client.post(
            self.url(ref, "cancel")).status_code, 409)

    def test_annulation_refusee_si_pointe(self):
        ref = self.inscrire()
        reg = Registration.objects.get(reference=ref)
        Attendance.objects.create(
            registration=reg, checked_by=self.event.organizer)
        self.assertEqual(self.client.post(
            self.url(ref, "cancel")).status_code, 409)
        self.assertFalse(Cancellation.objects.exists())

    def test_annulation_refusee_si_evenement_commence(self):
        ref = self.inscrire()
        Event.objects.filter(pk=self.event.pk).update(
            start_date=timezone.now() - timedelta(hours=1)
        )
        self.assertEqual(self.client.post(
            self.url(ref, "cancel")).status_code, 409)

    def test_place_liberee_puis_proposee_a_la_liste_d_attente(self):
        ref = self.inscrire()
        pris = self.event.registrations.filter(
            attendance_mode="ONSITE").count()
        EventCapacity.objects.update_or_create(
            event=self.event, defaults={"onsite_capacity": pris}
        )
        self.assertEqual(remaining_onsite(self.event.pk), 0)
        WaitingEntry.objects.create(
            event=self.event, full_name="Sidi Attente", email="attente@example.org",
            category=self.category, consent_at=timezone.now(),
        )
        reponse = self.client.post(self.url(ref, "cancel")).json()
        self.assertEqual(reponse["promoted"], 1)
        self.assertEqual(remaining_onsite(self.event.pk), 0)
        self.assertTrue(
            Registration.objects.filter(email="attente@example.org").exists()
        )
