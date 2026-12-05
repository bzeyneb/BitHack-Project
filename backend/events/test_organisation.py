import io

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APITestCase

from documents.attestations import issue_attestations
from events.models import Event, OrganisationMember
from registrations.models import Registration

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
class OrganisationTests(APITestCase):

    def setUp(self):
        call_command("seed_demo", "--publier-conference", stdout=io.StringIO())
        self.event = Event.objects.get(slug="kit-conference-internationale-ia")
        self.base = f"/api/m1/events/{self.event.pk}"

    def login(self, name):
        self.client.force_authenticate(User.objects.get(username=name))

    def test_kit_committee_has_three_free_volunteers(self):
        volunteers = OrganisationMember.objects.filter(role="VOLUNTEER")
        self.assertEqual(volunteers.count(), 3)
        self.assertEqual(
            Registration.objects.filter(
                category__name="VOLUNTEER", amount=0, payment_status="PAID"
            ).count(), 3)

    def test_each_role_sees_only_what_concerns_it(self):
        for name, payments, manage in (
            ("dir.labo", 200, True), ("tresorier", 200, False),
            ("benevole1", 403, False), ("logistique", 403, False),
        ):
            self.login(name)
            self.assertEqual(self.client.get(f"{self.base}/payments/").status_code, payments, name)
            data = self.client.get(f"{self.base}/organisation/").json()
            self.assertEqual(data["can_manage"], manage, name)
        self.login("etudiant")
        self.assertEqual(self.client.get(f"{self.base}/organisation/").status_code, 403)
        self.login("tresorier")
        response = self.client.post(f"{self.base}/organisation/", {"username": "etudiant", "role": "VOLUNTEER"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_volunteer_may_scan_but_other_members_may_not(self):
        target = self.event.registrations.filter(payment_status="PAID", category__name="STUDENT").first()
        url = f"/api/payments/registrations/{target.reference}/check-in/"
        self.login("logistique")
        self.assertEqual(self.client.post(url).status_code, 403)
        self.login("benevole1")
        self.assertEqual(self.client.post(url).status_code, 200)

    def test_organisation_certificates(self):
        call_command("demo_phase", "termine", stdout=io.StringIO())
        self.event.refresh_from_db()
        created = issue_attestations(self.event, self.event.organizer)
        self.assertEqual((created["organisation"], created["volunteer"]), (4, 3))
