import io

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APITestCase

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
class EventDocumentTests(APITestCase):

    def setUp(self):
        call_command("seed_demo", stdout=io.StringIO())
        self.event = Event.objects.get(slug__startswith="kit-journee-etude")
        Event.objects.filter(pk=self.event.pk).update(objectives="")
        self.base = f"/api/m1/events/{self.event.pk}/documents/"
        self.client.force_authenticate(self.event.organizer)

    def upload(self, name="projet.pdf", content=b"%PDF-1.4 contenu"):
        return self.client.post(
            self.base, {"file": SimpleUploadedFile(name, content)},
            format="multipart",
        )

    def test_upload_is_checked_stored_and_replaces_the_same_name(self):
        self.assertEqual(self.upload("a.exe").status_code, 400)
        self.assertEqual(self.upload("faux.pdf", b"bonjour").status_code, 400)
        self.assertEqual(self.upload().status_code, 201)
        self.assertEqual(self.upload().status_code, 201)
        self.assertEqual(self.upload("notes.docx", b"PK\x03\x04x").status_code, 201)
        self.assertEqual(len(self.client.get(self.base).data), 2)
        detail = self.client.get(f"/api/m1/events/{self.event.pk}/").data
        self.assertEqual(len(detail["documents"]), 2)

    def test_access_follows_the_validation_circuit(self):
        url = self.upload().data["url"]
        self.client.force_authenticate(User.objects.get(username="etudiant"))
        self.assertEqual(self.client.get(url).status_code, 404)
        chief = User.objects.get(username="chef.dept")
        self.client.force_authenticate(chief)
        self.assertEqual(self.client.get(url).status_code, 404)
        # Soumission possible avec un document sans texte d'objectifs.
        self.client.force_authenticate(self.event.organizer)
        response = self.client.post(f"/api/m1/events/{self.event.pk}/submit/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.upload("tard.pdf").status_code, 400)
        self.client.force_authenticate(chief)
        self.assertEqual(self.client.get(url).status_code, 200)
