import io
import json
import zipfile
from datetime import timedelta

from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from events.models import Event
from registrations.models import Registration
from submissions.models import Submission

from .models import ArchiveDeposit

STOCK = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(DEBUG=True, STORAGES=STOCK)
class ArchivageTests(TestCase):
    def setUp(self):
        call_command("seed_demo", stdout=io.StringIO())
        self.event = Event.objects.get(slug__startswith="kit-conference-internationale-ia")
        self.orga = self.event.organizer
        self.orga.groups.add(Group.objects.get_or_create(name="A2")[0])
        self.client = APIClient()
        self.client.force_authenticate(self.orga)
        self.base = f"/api/payments/events/{self.event.pk}"

    def vider(self):
        """Aucune communication retenue (la demo en contient deja)."""
        Submission.objects.filter(event=self.event).update(is_withdrawn=True)

    def retenir(self):
        """Une communication retenue : acceptee, non retiree, auteur inscrit et payant."""
        s = Submission.objects.filter(
            event=self.event, decision=Submission.Decision.ACCEPTED).first()
        Submission.objects.filter(pk=s.pk).update(is_withdrawn=False)
        a = s.authors.first()
        reg = Registration.objects.filter(event=self.event).first()
        Registration.objects.filter(pk=reg.pk).update(
            email=a.email, payment_status=Registration.PaymentStatus.PAID)

    def test_rapport_et_actes(self):
        r = self.client.get(f"{self.base}/rapport-final.pdf")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"%PDF"))
        self.vider()
        self.assertEqual(self.client.get(f"{self.base}/livre-actes.pdf").status_code, 400)
        self.retenir()
        r = self.client.get(f"{self.base}/livre-actes.pdf")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"%PDF"))

    def test_acces_refuse_aux_autres(self):
        autre = APIClient()
        self.assertIn(autre.get(f"{self.base}/rapport-final.pdf").status_code, (401, 403))

    def test_archive_zip(self):
        self.retenir()
        r = self.client.get(f"{self.base}/archive.zip")
        self.assertEqual(r.status_code, 200)
        z = zipfile.ZipFile(io.BytesIO(r.content))
        noms = z.namelist()
        self.assertIn("metadonnees.json", noms)
        self.assertIn("livre-d-actes.pdf", noms)
        self.assertIn("rapport-final.pdf", noms)
        self.assertIn("rapport-final.pdf", json.loads(z.read("metadonnees.json"))["fichiers"])

    def test_depots_ordre_et_idempotence(self):
        url = f"{self.base}/depots/"
        self.vider()
        self.assertEqual(self.client.post(url, {"target": "BIB"}, format="json").status_code, 409)
        self.retenir()
        self.assertEqual(self.client.post(url, {"target": "ASJP"}, format="json").status_code, 409)
        self.assertEqual(self.client.post(url, {"target": "XXX"}, format="json").status_code, 400)
        b = self.client.post(url, {"target": "BIB"}, format="json")
        self.assertEqual(b.status_code, 201)
        b2 = self.client.post(url, {"target": "BIB"}, format="json")
        self.assertEqual(b2.json()["reference"], b.json()["reference"])
        a = self.client.post(url, {"target": "ASJP"}, format="json")
        self.assertEqual(a.status_code, 201)
        self.assertTrue(a.json()["doi"].startswith("10.99999/"))
        self.assertEqual(ArchiveDeposit.objects.filter(event=self.event).count(), 2)
        self.assertEqual(len(self.client.get(url).json()["deposits"]), 2)
