import io

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from pypdf import PdfReader
from rest_framework.test import APITestCase

from events.models import Event

from .models import ScientificSession, SessionCommunication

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
class EditionTests(APITestCase):

    def setUp(self):
        call_command("seed_demo", "--publier-conference", stdout=io.StringIO())
        self.event = Event.objects.get(slug="kit-conference-internationale-ia")
        session = ScientificSession.objects.create(
            event=self.event, title="Session A", room="Amphi",
            start_at=self.event.start_date,
            end_at=self.event.start_date.replace(hour=12),
        )
        self.kept = self.event.submissions.get(title__startswith="Traitement")
        self.gone = self.event.submissions.get(title__startswith="Capteurs")
        for position, item in enumerate((self.kept, self.gone), 1):
            SessionCommunication.objects.create(
                session=session, submission=item,
                presenter=item.authors.first(), position=position,
            )
        self.gone.is_withdrawn = True
        self.gone.save()

    def read(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, url)
        return " ".join(
            page.extract_text()
            for page in PdfReader(io.BytesIO(response.content)).pages
        )

    def test_withdrawn_talk_is_absent_from_public_editions(self):
        self.client.force_authenticate(User.objects.get(username="dir.labo"))
        self.client.post(f"/api/programs/events/{self.event.pk}/publish/")
        self.client.force_authenticate(None)
        for name in ("programme", "resumes"):
            content = self.read(f"/api/programs/public/{self.event.slug}/{name}.pdf")
            self.assertIn("hassaniya", content)
            self.assertNotIn("Capteurs", content)

    def test_unpublished_and_private_lists_are_protected(self):
        base = f"/api/programs/events/{self.event.pk}"
        self.assertEqual(
            self.client.get(f"/api/programs/public/{self.event.slug}/resumes.pdf").status_code, 404)
        self.client.force_authenticate(User.objects.get(username="etudiant"))
        self.assertEqual(self.client.get(f"{base}/participants.pdf").status_code, 403)
        self.client.force_authenticate(User.objects.get(username="dir.labo"))
        self.assertIn("Participant 01", self.read(f"{base}/participants.pdf"))
        self.assertIn("Signature", self.read(f"{base}/emargement.pdf"))
