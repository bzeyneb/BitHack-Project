import io
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.test import APITestCase

from core.models import AuditLog
from events.models import Event, Room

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
class RoomAndFormatTests(APITestCase):

    def setUp(self):
        cache.clear()
        call_command("seed_demo", "--publier-conference", stdout=io.StringIO())
        self.event = Event.objects.get(slug="kit-conference-internationale-ia")

    def login(self, name):
        self.client.force_authenticate(User.objects.get(username=name))

    def test_six_rooms_and_r13_mock(self):
        self.assertEqual(Room.objects.count(), 6)
        listed = self.client.get("/api/r13/rooms/").json()
        self.assertEqual(len(listed), 2)
        room = Room.objects.get(name="Auditorium central")
        start, end = room.external_bookings[0]
        url = f"/api/r13/rooms/{room.pk}/availability/"
        self.assertFalse(self.client.get(url, {"start": start, "end": end}).json()["available"])

    def test_busy_or_foreign_room_is_refused_for_a_proposal(self):
        room = Room.objects.get(name="Auditorium central")
        start = parse_datetime(room.external_bookings[0][0])
        self.login("enseignant")
        body = {
            "title": "X", "event_type": "SEMINAR", "room": room.pk,
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(hours=2)).isoformat(),
        }
        response = self.client.post("/api/m1/events/", body, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("occupée", str(response.json()))
        body["room"] = Room.objects.get(name="Salle de conférences LabGED").pk
        self.assertEqual(self.client.post("/api/m1/events/", body, format="json").status_code, 400)
        body["room"] = Room.objects.get(name="Salle 12").pk
        response = self.client.post("/api/m1/events/", body, format="json")
        self.assertEqual(response.status_code, 201, response.content)

    def test_session_needs_known_room_and_link_when_hybrid(self):
        self.login("dir.labo")
        url = f"/api/programs/events/{self.event.pk}/sessions/"
        body = {
            "title": "S", "session_type": "ORAL", "mode": "ONSITE", "room": "Amphi A",
            "start_at": self.event.start_date.isoformat(),
            "end_at": (self.event.start_date + timedelta(hours=1)).isoformat(),
        }
        self.assertEqual(self.client.post(url, body, format="json").status_code, 400)
        body.update(mode="HYBRID", meeting_url="https://meet.example.com/a", room="Salle imaginaire")
        self.assertEqual(self.client.post(url, body, format="json").status_code, 400)
        body["room"] = "Amphi A"
        response = self.client.post(url, body, format="json")
        self.assertEqual(response.status_code, 201, response.content)

    def test_online_price_and_logged_tariff_change(self):
        category = self.event.registration_categories.get(name="STUDENT")
        register = lambda mail, mode: self.client.post(
            f"/api/payments/events/{self.event.pk}/register/",
            {"full_name": "P", "email": mail, "category_id": category.pk,
             "consent": True, "attendance_mode": mode}, format="json").json()
        self.assertEqual(float(register("a@x.test", "ONSITE")["amount"]), 1000)
        self.assertEqual(float(register("b@x.test", "ONLINE")["amount"]), 500)
        url = f"/api/m1/events/{self.event.pk}/tariffs/"
        self.login("dir.labo")
        body = {"category": category.pk, "price": "1200", "online_price": "600"}
        self.assertEqual(self.client.put(url, body, format="json").status_code, 400)
        body["reason"] = "Ajustement"
        self.assertEqual(self.client.put(url, body, format="json").status_code, 200)
        log = AuditLog.objects.get(target_type="RegistrationCategory")
        self.assertEqual(log.details["before"]["price"], "1000.00")
        self.login("tresorier")
        self.assertEqual(self.client.put(url, body, format="json").status_code, 403)
