from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.models import Institution
from documents.models import Attendance
from events.models import Event
from registrations.models import Registration

from .models import CategoryOnlinePrice, EventConfig, OrganizationMember, RegistrationInfo

User = get_user_model()


class SeedDemoTests(TestCase):
    def setUp(self):
        organisateur = User.objects.create_user("organisateur", password="MotDePasseSolide-2026")
        ats = User.objects.create_user("ats", password="MotDePasseSolide-2026")
        ats.groups.add(Group.objects.get_or_create(name="A3")[0])
        institution = Institution.objects.create(
            name="Université Test", type=Institution.InstitutionType.UNIVERSITY
        )
        self.evenement = Event.objects.create(
            title="Journée d'étude test", slug="journee-etude-test",
            event_type=Event.EventType.STUDY_DAY, organizer=organisateur,
            institution=institution, start_date=timezone.now(),
            end_date=timezone.now() + timedelta(days=1),
        )

    def lancer(self):
        sortie = StringIO()
        call_command("seed_demo", stdout=sortie)
        return sortie.getvalue()

    def test_donnees_completes_et_coherentes(self):
        self.lancer()
        regs = Registration.objects.filter(event=self.evenement)
        self.assertEqual(regs.count(), 30)
        # 30 noms differents
        self.assertEqual(len({r.full_name for r in regs}), 30)
        # consentement et mode partout
        self.assertEqual(RegistrationInfo.objects.filter(registration__in=regs).count(), 30)
        en_ligne = RegistrationInfo.objects.filter(mode="ONLINE").count()
        self.assertGreater(en_ligne, 0)
        self.assertGreater(regs.count() - en_ligne, 0)
        # le montant d'une inscription en ligne est le tarif en ligne
        info = RegistrationInfo.objects.filter(mode="ONLINE").first()
        prix = CategoryOnlinePrice.objects.get(category=info.registration.category).price
        self.assertEqual(info.registration.amount, prix)
        # capacite et comite
        self.assertEqual(EventConfig.objects.get(event=self.evenement).capacity_onsite, 40)
        self.assertEqual(OrganizationMember.objects.filter(event=self.evenement).count(), 4)
        # des presences, les en ligne pointees par le compte systeme
        self.assertGreater(Attendance.objects.count(), 0)
        for presence in Attendance.objects.filter(registration__info__mode="ONLINE"):
            self.assertEqual(presence.checked_by.username, "pointage-en-ligne")

    def test_repetable_sans_doublon(self):
        self.lancer()
        avant = (Registration.objects.count(), Attendance.objects.count(),
                 OrganizationMember.objects.count(), CategoryOnlinePrice.objects.count())
        self.lancer()
        apres = (Registration.objects.count(), Attendance.objects.count(),
                 OrganizationMember.objects.count(), CategoryOnlinePrice.objects.count())
        self.assertEqual(avant, apres)

    def test_complete_les_anciennes_inscriptions_sans_consentement(self):
        self.lancer()
        RegistrationInfo.objects.all().delete()  # situation d'avant la mise a jour
        self.lancer()
        self.assertEqual(RegistrationInfo.objects.count(), 30)

    def test_la_demo_ne_depasse_pas_la_capacite(self):
        self.lancer()
        presentiel = Registration.objects.exclude(info__mode="ONLINE").count()
        self.assertLessEqual(presentiel, 40)
