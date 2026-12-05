import io

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APITestCase

from events.models import Event
from registrations.models import Payment, Registration

from .models import Notification
from .notifications import send_email_later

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
class NotificationTests(APITestCase):

    def setUp(self):
        call_command("seed_demo", stdout=io.StringIO())
        self.organizer = User.objects.get(username="dir.labo")
        self.external = User.objects.get(username="auteur.externe")
        self.event = Event.objects.get(slug="kit-conference-internationale-ia")

    def titles(self, username):
        return list(
            Notification.objects.filter(user__username=username)
            .values_list("title", flat=True)
        )

    def test_seed_is_silent(self):
        self.assertEqual(Notification.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_validation_reaches_each_level(self):
        self.client.force_authenticate(self.organizer)
        r = self.client.post(f"/api/m1/events/{self.event.pk}/submit/")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.titles("doyen"), ["Manifestation à valider"])

        self.client.force_authenticate(User.objects.get(username="doyen"))
        r = self.client.post(
            f"/api/m1/n2/events/{self.event.pk}/decision/",
            {"decision": "APPROVED", "comment": "Favorable",
             "allocated_resources": "Aucune"},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.titles("rectorat"), ["Manifestation à valider"])
        self.assertEqual(
            sorted(self.titles("dir.labo")),
            ["Chevauchement de dates", "Manifestation validée"],
        )

    def test_external_gets_email_and_internal_does_not(self):
        with self.captureOnCommitCallbacks(execute=True):
            for user in (self.external, self.organizer):
                Notification.objects.create(
                    user=user, type="SYSTEM", title="Test", message="Corps"
                )
            Notification.objects.bulk_create([
                Notification(
                    user=self.external, type="SYSTEM",
                    title="Lot", message="Corps",
                )
            ])
        self.assertEqual(
            [m.to for m in mail.outbox], [[self.external.email]] * 2
        )

    def test_participant_without_account_gets_payment_email(self):
        registration = Registration.objects.filter(
            payment_status="PENDING"
        ).first()
        with self.captureOnCommitCallbacks(execute=True):
            Payment.objects.create(
                registration=registration,
                amount=registration.amount,
                status="FAILED",
            )
        self.assertEqual(mail.outbox[-1].to, [registration.email])
        self.assertEqual(mail.outbox[-1].subject, "Paiement échoué")

    def test_each_account_sees_only_its_own(self):
        mine = Notification.objects.create(
            user=self.external, type="SYSTEM", title="A", message="a"
        )
        other = Notification.objects.create(
            user=self.organizer, type="SYSTEM", title="B", message="b"
        )
        self.assertIn(self.client.get("/api/notifications/").status_code, (401, 403))
        self.client.force_authenticate(self.external)
        data = self.client.get("/api/notifications/").json()
        self.assertEqual([n["id"] for n in data["results"]], [mine.pk])
        self.assertEqual(data["unread_count"], 1)
        self.assertEqual(
            self.client.post(f"/api/notifications/{other.pk}/read/").status_code,
            404,
        )
        r = self.client.post(f"/api/notifications/{mine.pk}/read/")
        self.assertEqual(r.json()["unread_count"], 0)

@override_settings(EMAIL_HOST_USER="compte@smtp.test")
class RealServerTests(APITestCase):

    def test_fictitious_addresses_are_never_sent_to_a_real_server(self):
        with self.captureOnCommitCallbacks(execute=True):
            send_email_later("personne@example.com", "T", "C")
            send_email_later("personne@univ.test", "T", "C")
        self.assertEqual([m.to for m in mail.outbox], [["personne@univ.test"]])

