import json

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from events.models import Event

User = get_user_model()


@override_settings(DEBUG=True, REGISTRATION_REQUIRES_LOGIN=True)
class CompteRequisTests(TestCase):
    def setUp(self):
        import io
        call_command("seed_demo", stdout=io.StringIO())
        self.event = Event.objects.get(slug__startswith="kit-conference-internationale-ia")
        Event.objects.filter(pk=self.event.pk).update(
            status="PUBLISHED",
            start_date=timezone.now() + timezone.timedelta(days=30),
            end_date=timezone.now() + timezone.timedelta(days=32),
        )
        self.categorie = self.event.registration_categories.get(name="STUDENT")
        self.user = User.objects.get(username="etudiant")

    def inscrire(self, email):
        return self.client.post(
            f"/api/payments/events/{self.event.pk}/register/",
            json.dumps({"full_name": "Test", "email": email,
                        "category_id": self.categorie.pk,
                        "attendance_mode": "ONSITE", "consent": True}),
            content_type="application/json",
        )

    def test_visiteur_non_connecte_refuse(self):
        self.assertEqual(self.inscrire("nouveau@example.org").status_code, 403)

    def test_autre_adresse_refusee(self):
        self.client.force_login(self.user)
        self.assertEqual(self.inscrire("autre@example.org").status_code, 403)

    def test_compte_connecte_accepte(self):
        self.client.force_login(self.user)
        self.assertEqual(self.inscrire(self.user.email).status_code, 201)

    @override_settings(REGISTRATION_REQUIRES_LOGIN=False)
    def test_reglage_desactive(self):
        self.assertEqual(self.inscrire("libre@example.org").status_code, 201)
