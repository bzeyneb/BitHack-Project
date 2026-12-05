import io
import json
import uuid

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client, TestCase, override_settings

from events.models import Event
from registrations.models import Registration, RegistrationCategory

from .models import EventCapacity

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
class RegistrationRulesTests(TestCase):

    def setUp(self):
        cache.clear()
        call_command("seed_demo", "--publier-conference", stdout=io.StringIO())
        self.event = Event.objects.get(slug="kit-conference-internationale-ia")
        self.student = RegistrationCategory.objects.get(
            event=self.event, name="STUDENT"
        )

    def register(self, **changes):
        body = {
            "full_name": "Nouvelle Personne",
            "email": f"{uuid.uuid4().hex}@example.com",
            "category_id": self.student.pk,
            "consent": True,
            **changes,
        }
        return self.client.post(
            f"/api/payments/events/{self.event.pk}/register/",
            json.dumps(body),
            content_type="application/json",
        )

    def test_consent_is_required_and_recorded(self):
        self.assertEqual(self.register(consent=False).status_code, 400)
        response = self.register()
        self.assertEqual(response.status_code, 201)
        saved = Registration.objects.get(reference=response.json()["reference"])
        self.assertIsNotNone(saved.consent_at)

    def test_reserved_category_is_never_self_service(self):
        guest = RegistrationCategory.objects.get(event=self.event, name="GUEST")
        guest.is_active = True
        guest.save()
        names = [
            item["name"]
            for item in self.client.get(
                f"/api/payments/events/{self.event.pk}/categories/"
            ).json()
        ]
        self.assertNotIn("GUEST", names)
        self.assertEqual(self.register(category_id=guest.pk).status_code, 400)

    def test_unpublished_event_is_closed(self):
        Event.objects.filter(pk=self.event.pk).update(status="DRAFT")
        self.assertEqual(self.register().status_code, 400)

    def test_onsite_capacity_closes_onsite_only(self):
        EventCapacity.objects.filter(event=self.event).update(
            onsite_capacity=Registration.objects.filter(event=self.event).count()
        )
        self.assertEqual(self.register().status_code, 409)
        self.assertEqual(
            self.register(attendance_mode="ONLINE").status_code, 201
        )


@override_settings(
    DEBUG=True,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class ParticipantExportTests(TestCase):

    def test_organizer_and_assigned_ats_only(self):
        call_command("seed_demo", "--publier-conference", stdout=io.StringIO())
        event = Event.objects.get(slug="kit-conference-internationale-ia")
        url = f"/api/payments/ats/events/{event.pk}/export/"
        for username, expected in (
            ("dir.labo", 200), ("ats.accueil", 200),
            ("enseignant", 403), ("etudiant", 403),
        ):
            self.client.force_login(User.objects.get(username=username))
            self.assertEqual(self.client.get(url).status_code, expected, username)


class ExternalSignupTests(TestCase):

    def setUp(self):
        cache.clear()
        self.secret = uuid.uuid4().hex + "Aa!"

    def signup(self, client=None, **changes):
        body = {
            "first_name": "Awa", "last_name": "Ndiaye",
            "email": "awa@example.com", "institution": "Université de Dakar",
            "country": "Sénégal", "password": self.secret, "consent": True,
            **changes,
        }
        return (client or self.client).post(
            "/api/accounts/register/", json.dumps(body),
            content_type="application/json",
        )

    def test_creates_external_account_and_logs_in(self):
        response = self.signup()
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username="awa@example.com")
        self.assertTrue(user.profile.is_external)
        self.assertEqual(user.profile.institution.type, "EXTERNAL")
        self.assertFalse(user.groups.exists())
        self.assertFalse(user.is_staff)
        self.assertEqual(self.client.get("/api/m1/auth/me/").status_code, 200)
        self.assertEqual(self.signup(email="AWA@example.com").status_code, 409)

    def test_refusals(self):
        self.assertEqual(self.signup(consent=False).status_code, 400)
        self.assertEqual(self.signup(password="123").status_code, 400)
        self.assertEqual(self.signup(email="pas-une-adresse").status_code, 400)
        self.assertEqual(
            self.signup(Client(enforce_csrf_checks=True)).status_code, 403
        )
        self.assertFalse(User.objects.exists())
