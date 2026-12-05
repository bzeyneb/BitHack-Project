import io
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APITestCase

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
class DashboardTests(APITestCase):

    def setUp(self):
        call_command("seed_demo", "--publier-conference", stdout=io.StringIO())

    def get(self, username, scope):
        self.client.force_authenticate(User.objects.get(username=username))
        return self.client.get(f"/api/dashboards/{scope}/")

    def test_organizer_figures(self):
        totals = self.get("dir.labo", "organizer").json()["totals"]
        self.assertEqual(totals["events"], 2)
        self.assertEqual(totals["submissions"], 12)
        self.assertEqual(totals["registrations"], 32)
        self.assertEqual(totals["payable"], 30)
        self.assertGreater(Decimal(str(totals["revenue"])), 0)

    def test_rectorate_matches_faculty(self):
        faculty = self.get("doyen", "faculty").json()["totals"]
        data = self.get("rectorat", "rectorate").json()
        self.assertEqual(
            len([f for f in data["faculties"] if f["name"].startswith("Faculté")]),
            8,
        )
        mine = next(
            f for f in data["faculties"]
            if f["name"] == "Faculté de Technologie"
        )
        for key in ("events", "registrations", "paid", "revenue",
                    "estimated_budget"):
            self.assertEqual(mine[key], faculty[key], key)
            self.assertEqual(
                sum(Decimal(str(f[key])) for f in data["faculties"]),
                Decimal(str(data["totals"][key])),
                key,
            )

    def test_access_rules(self):
        for username, scope in (
            ("etudiant", "organizer"),
            ("ats.accueil", "organizer"),
            ("dir.labo", "faculty"),
            ("doyen", "rectorate"),
        ):
            self.assertEqual(self.get(username, scope).status_code, 403)
        other = self.get("president", "organizer").json()
        self.assertEqual(other["events"], [])
