import io
import json
import zipfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import Client, TestCase
from django.utils import timezone
from pypdf import PdfReader

from accounts.models import Institution
from events.models import Event, Theme
from registrations.models import Registration, RegistrationCategory
from submissions.models import Submission, SubmissionAuthor

from .models import ArchiveDeposit

User = get_user_model()
MDP = "MotDePasseSolide-2026"
API = "/api/payments"


def texte_pdf(contenu):
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(contenu)).pages)


class ActesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.organisateur = User.objects.create_user(
            "organisateur", password=MDP)
        self.organisateur.groups.add(Group.objects.get_or_create(name="A2")[0])
        self.autre = User.objects.create_user("autre_org", password=MDP)
        self.autre.groups.add(Group.objects.get_or_create(name="A2")[0])
        self.doyen = User.objects.create_user("doyen", password=MDP)
        self.doyen.groups.add(Group.objects.get_or_create(name="N2")[0])
        self.institution = Institution.objects.create(
            name="Université Test", type=Institution.InstitutionType.UNIVERSITY
        )
        self.evenement = Event.objects.create(
            title="Journée d'étude test", slug="journee-etude-test",
            event_type=Event.EventType.STUDY_DAY, organizer=self.organisateur,
            institution=self.institution, location="Amphi A",
            start_date=timezone.now(), end_date=timezone.now() + timedelta(days=1),
        )
        self.theme = Theme.objects.create(
            event=self.evenement, name="Cybersécurité")
        self.categorie = RegistrationCategory.objects.create(
            event=self.evenement, name="PRESENTER", price=5000
        )

    def communication(self, titre="Chiffrement léger"):
        """Communication acceptee, dont l'auteur est inscrit et a paye (RG-08)."""
        s = Submission.objects.create(
            event=self.evenement, theme=self.theme, submitted_by=self.organisateur,
            title=titre, abstract="Résumé de test.", keywords="crypto, iot",
            original_file="submissions/original/test.pdf",
            anonymous_file="submissions/anonymous/test.pdf",
            decision="ACCEPTED", decided_by=self.organisateur, decided_at=timezone.now(),
        )
        SubmissionAuthor.objects.create(
            submission=s, full_name="Amina Benali", email="amina@test.dz",
            institution=self.institution, author_order=1,
        )
        Registration.objects.create(
            event=self.evenement, full_name="Amina Benali", email="amina@test.dz",
            category=self.categorie, amount=5000,
            payment_status=Registration.PaymentStatus.PAID,
        )
        return s

    def url(self, fin):
        return f"{API}/org/events/{self.evenement.pk}/{fin}"

    def deposer(self, cible):
        return self.client.post(
            self.url("depots/"), json.dumps({"target": cible}), content_type="application/json"
        )

    # --- livre d'actes ---------------------------------------------
    def test_livre_d_actes(self):
        self.client.force_login(self.organisateur)
        self.assertEqual(self.client.get(
            self.url("actes.pdf")).status_code, 404)
        self.communication()
        r = self.client.get(self.url("actes.pdf"))
        self.assertEqual(r.status_code, 200)
        t = texte_pdf(r.content)
        for attendu in ("LIVRE D'ACTES", "Chiffrement léger", "Amina Benali", "Version finale 1"):
            self.assertIn(attendu, t)
        self.assertNotIn("amina@test.dz", t)  # RG-12 : pas d'e-mail publie

    def test_livre_d_actes_acces(self):
        self.communication()
        self.assertEqual(self.client.get(
            self.url("actes.pdf")).status_code, 401)
        self.client.force_login(self.autre)
        self.assertEqual(self.client.get(
            self.url("actes.pdf")).status_code, 403)
        self.client.force_login(self.doyen)
        self.assertEqual(self.client.get(
            self.url("actes.pdf")).status_code, 200)

    def test_archive_zip_contient_le_livre_d_actes(self):
        self.communication()
        self.client.force_login(self.organisateur)
        z = zipfile.ZipFile(io.BytesIO(
            self.client.get(self.url("archive.zip")).content))
        self.assertIn("livre-d-actes.pdf", z.namelist())

    # --- depots BIB et ASJP ----------------------------------------
    def test_depot_refuse_sans_communication(self):
        self.client.force_login(self.organisateur)
        self.assertEqual(self.deposer("BIB").status_code, 409)

    def test_asjp_apres_bib_uniquement(self):
        self.communication()
        self.client.force_login(self.organisateur)
        self.assertEqual(self.deposer("ASJP").status_code, 409)
        bib = self.deposer("BIB")
        self.assertEqual(bib.status_code, 201)
        self.assertTrue(bib.json()["reference"].startswith("BIB-"))
        self.assertEqual(bib.json()["items"], 1)
        self.assertTrue(bib.json()["simulated"])
        asjp = self.deposer("ASJP")
        self.assertEqual(asjp.status_code, 201)
        self.assertTrue(asjp.json()["doi"].startswith("10.99999/"))

    def test_depot_idempotent(self):
        self.communication()
        self.client.force_login(self.organisateur)
        premier = self.deposer("BIB").json()
        second = self.deposer("BIB")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["reference"], premier["reference"])
        self.assertEqual(ArchiveDeposit.objects.count(), 1)

    def test_cible_invalide(self):
        self.communication()
        self.client.force_login(self.organisateur)
        self.assertEqual(self.deposer("AUTRE").status_code, 400)

    def test_liste_des_depots(self):
        self.communication()
        self.client.force_login(self.organisateur)
        self.deposer("BIB")
        d = self.client.get(self.url("depots/")).json()
        self.assertEqual(d["communications"], 1)
        self.assertEqual([x["target"] for x in d["deposits"]], ["BIB"])

    def test_depot_reserve_a_l_organisateur(self):
        self.communication()
        self.assertEqual(self.client.get(self.url("depots/")).status_code, 401)
        self.client.force_login(self.autre)
        self.assertEqual(self.deposer("BIB").status_code, 403)
        self.client.force_login(self.doyen)  # N2 : lecture seule
        self.assertEqual(self.client.get(self.url("depots/")).status_code, 200)
        self.assertEqual(self.deposer("BIB").status_code, 403)
        self.assertEqual(ArchiveDeposit.objects.count(), 0)

    def test_depot_protege_contre_le_csrf(self):
        self.communication()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.organisateur)
        corps = json.dumps({"target": "BIB"})
        sans = client.post(self.url("depots/"), corps,
                           content_type="application/json")
        self.assertEqual(sans.status_code, 403)
        # la page lit le cookie envoye par le GET et le renvoie dans l'en-tete
        client.get(self.url("depots/"))
        jeton = client.cookies["csrftoken"].value
        avec = client.post(
            self.url("depots/"), corps, content_type="application/json",
            HTTP_X_CSRFTOKEN=jeton,
        )
        self.assertEqual(avec.status_code, 201)
