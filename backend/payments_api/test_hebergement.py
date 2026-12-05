import io
import json
from datetime import timedelta

from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from events.models import Event

from .models import Lodging, LodgingBooking

STOCK = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(DEBUG=True, STORAGES=STOCK)
class HebergementTests(TestCase):
    def setUp(self):
        call_command("seed_demo", stdout=io.StringIO())
        self.event = Event.objects.get(slug__startswith="kit-conference-internationale-ia")
        Event.objects.filter(pk=self.event.pk).update(
            status="PUBLISHED", format="ONSITE",
            start_date=timezone.now() + timedelta(days=30),
            end_date=timezone.now() + timedelta(days=32))
        self.event.refresh_from_db()
        self.categorie = self.event.registration_categories.get(name="STUDENT")
        self.client = APIClient()
        self.lodging = Lodging.objects.create(event=self.event, name="Cité A", places=1)

    def inscrire(self, email, payer=True):
        r = self.client.post(
            f"/api/payments/events/{self.event.pk}/register/",
            json.dumps({"full_name": "Test", "email": email,
                        "category_id": self.categorie.pk, "attendance_mode": "ONSITE",
                        "consent": True}), content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        ref = r.json()["reference"]
        if payer:
            self.client.post(f"/api/payments/registrations/{ref}/pay/",
                             json.dumps({"outcome": "success"}),
                             content_type="application/json")
        return ref

    def reserver(self, ref):
        return self.client.post(
            f"/api/payments/registrations/{ref}/lodging/",
            json.dumps({"lodging_id": self.lodging.pk}), content_type="application/json")

    def test_reservation_quota_et_liberation(self):
        a = self.inscrire("a@example.org")
        b = self.inscrire("b@example.org")
        self.assertEqual(self.reserver(a).status_code, 200)
        self.assertEqual(self.reserver(b).status_code, 409)  # quota atteint
        self.client.delete(f"/api/payments/registrations/{a}/lodging/")
        self.assertEqual(self.reserver(b).status_code, 200)

    def test_paiement_requis(self):
        ref = self.inscrire("c@example.org", payer=False)
        self.assertEqual(self.reserver(ref).status_code, 403)

    def test_annulation_libere_la_place(self):
        a = self.inscrire("d@example.org")
        self.reserver(a)
        self.assertEqual(LodgingBooking.objects.count(), 1)
        r = self.client.post(f"/api/payments/registrations/{a}/cancel/")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(LodgingBooking.objects.count(), 0)

    def test_organisateur_gere_les_hebergements(self):
        orga = self.event.organizer
        orga.groups.add(Group.objects.get_or_create(name="A2")[0])
        c = APIClient()
        c.force_authenticate(orga)
        base = f"/api/payments/events/{self.event.pk}/hebergements/"
        self.assertEqual(c.post(base, {"name": "Cité B", "places": 0}, format="json").status_code, 400)
        r = c.post(base, {"name": "Cité B", "places": 5}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(c.get(base).json()), 2)
        self.assertEqual(c.get(f"/api/payments/events/{self.event.pk}/hebergements.csv").status_code, 200)
        self.assertEqual(c.delete(f"{base}{r.json()['id']}/").status_code, 204)
        self.assertIn(APIClient().get(base).status_code, (401, 403))
