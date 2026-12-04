import io
import json
import zipfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from pypdf import PdfReader

from accounts.models import Institution
from documents.models import Attendance
from events.models import Event
from registrations.models import Registration, RegistrationCategory

from .models import (
    Cancellation,
    EventConfig,
    Lodging,
    LodgingBooking,
    WaitingEntry,
)

User = get_user_model()
MDP = "MotDePasseSolide-2026"
API = "/api/payments"


def texte_pdf(contenu):
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(contenu)).pages)


class BonusTests(TestCase):
    def setUp(self):
        cache.clear()
        self.organisateur = User.objects.create_user(
            "organisateur", password=MDP)
        self.organisateur.groups.add(Group.objects.get_or_create(name="A2")[0])
        self.autre = User.objects.create_user("autre_org", password=MDP)
        self.autre.groups.add(Group.objects.get_or_create(name="A2")[0])
        institution = Institution.objects.create(
            name="Université Test", type=Institution.InstitutionType.UNIVERSITY
        )
        self.evenement = Event.objects.create(
            title="Journée d'étude test", slug="journee-etude-test",
            event_type=Event.EventType.STUDY_DAY, organizer=self.organisateur,
            institution=institution, location="Amphi A",
            start_date=timezone.now() + timedelta(days=10),
            end_date=timezone.now() + timedelta(days=11),
            estimated_budget=100000,
        )
        self.categorie = RegistrationCategory.objects.create(
            event=self.evenement, name="AUDITOR", price=3000
        )
        EventConfig.objects.create(event=self.evenement, capacity_onsite=2)

    # --- outils --------------------------------------------------
    def post(self, chemin, donnees=None):
        return self.client.post(
            f"{API}/{chemin}", json.dumps(donnees or {}), content_type="application/json"
        )

    def inscrire(self, email, mode="ONSITE", **extra):
        corps = {
            "full_name": f"Personne {email.split('@')[0]}", "email": email,
            "category_id": self.categorie.id, "mode": mode, "consent": True,
        }
        corps.update(extra)
        return self.post(f"events/{self.evenement.pk}/register/", corps)

    def payer(self, reference):
        return self.post(f"registrations/{reference}/pay/", {"outcome": "success"})

    def attente(self, email):
        return self.post(
            f"events/{self.evenement.pk}/waitlist/",
            {"full_name": f"Attente {email.split('@')[0]}", "email": email,
             "category_id": self.categorie.id, "consent": True},
        )

    def remplir(self):
        a = self.inscrire("a@test.dz").json()["reference"]
        b = self.inscrire("b@test.dz").json()["reference"]
        return a, b

    # --- IN-05 : liste d'attente et annulation -----------------------
    def test_capacite_atteinte_propose_la_liste_d_attente(self):
        self.remplir()
        r = self.inscrire("c@test.dz")
        self.assertEqual(r.status_code, 409)
        self.assertTrue(r.json()["waitlist"])

    def test_inscription_en_ligne_non_limitee_par_la_capacite(self):
        self.remplir()
        self.assertEqual(self.inscrire(
            "c@test.dz", mode="ONLINE").status_code, 201)

    def test_liste_d_attente_positions_et_refus(self):
        self.assertEqual(self.attente(
            "x@test.dz").status_code, 409)  # places libres
        self.remplir()
        self.assertEqual(self.attente("c@test.dz").json()["position"], 1)
        self.assertEqual(self.attente("d@test.dz").json()["position"], 2)
        self.assertEqual(self.attente("c@test.dz").status_code, 409)  # doublon
        self.assertEqual(self.attente(
            "a@test.dz").status_code, 409)  # deja inscrit

    def test_liste_d_attente_exige_le_consentement(self):
        self.remplir()
        r = self.post(
            f"events/{self.evenement.pk}/waitlist/",
            {"full_name": "X", "email": "x@test.dz",
                "category_id": self.categorie.id},
        )
        self.assertEqual(r.status_code, 400)

    def test_annulation_libere_la_place_et_notifie_le_premier(self):
        a, _ = self.remplir()
        self.attente("c@test.dz")
        self.attente("d@test.dz")
        mail.outbox.clear()
        r = self.post(f"registrations/{a}/cancel/")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["refund_due"])
        entree = WaitingEntry.objects.get(email="c@test.dz")
        self.assertIsNotNone(entree.notified_at)
        self.assertIsNone(WaitingEntry.objects.get(
            email="d@test.dz").notified_at)
        self.assertEqual([m.to for m in mail.outbox if "place" in m.subject.lower()],
                         [["c@test.dz"]])
        # la place est reservee : une autre personne ne peut pas la prendre
        self.assertEqual(self.inscrire("e@test.dz").status_code, 409)

    def test_inscription_avec_le_jeton_de_la_liste_d_attente(self):
        a, _ = self.remplir()
        self.attente("c@test.dz")
        self.post(f"registrations/{a}/cancel/")
        entree = WaitingEntry.objects.get(email="c@test.dz")
        info = self.client.get(f"{API}/waitlist/{entree.token}/").json()
        self.assertTrue(info["valid"])
        r = self.inscrire("c@test.dz", waitlist_token=str(entree.token))
        self.assertEqual(r.status_code, 201)
        entree.refresh_from_db()
        self.assertIsNotNone(entree.converted_at)
        # le jeton ne sert qu'une fois
        self.assertEqual(
            self.inscrire(
                "c2@test.dz", waitlist_token=str(entree.token)).status_code, 410
        )
        self.assertFalse(self.client.get(
            f"{API}/waitlist/{entree.token}/").json()["valid"])

    def test_jeton_pour_un_autre_email_ou_invalide(self):
        a, _ = self.remplir()
        self.attente("c@test.dz")
        self.post(f"registrations/{a}/cancel/")
        entree = WaitingEntry.objects.get(email="c@test.dz")
        self.assertEqual(
            self.inscrire("intrus@test.dz",
                          waitlist_token=str(entree.token)).status_code, 410
        )
        self.assertEqual(
            self.inscrire(
                "c@test.dz", waitlist_token="pas-un-jeton").status_code, 410
        )

    def test_place_reservee_expiree_est_de_nouveau_disponible(self):
        a, _ = self.remplir()
        self.attente("c@test.dz")
        self.post(f"registrations/{a}/cancel/")
        entree = WaitingEntry.objects.get(email="c@test.dz")
        entree.expires_at = timezone.now() - timedelta(minutes=1)
        entree.save()
        self.assertEqual(self.inscrire("e@test.dz").status_code, 201)
        self.assertFalse(self.client.get(
            f"{API}/waitlist/{entree.token}/").json()["valid"])
        self.assertEqual(
            self.inscrire(
                "c@test.dz", waitlist_token=str(entree.token)).status_code, 410
        )

    def test_annulation_d_une_inscription_payee_signale_le_remboursement(self):
        a, _ = self.remplir()
        self.payer(a)
        r = self.post(f"registrations/{a}/cancel/").json()
        self.assertTrue(r["refund_due"])
        self.assertEqual(r["refund_amount"], "3000.00")
        reg = Registration.objects.get(reference=a)
        self.assertEqual(reg.payment_status, Registration.PaymentStatus.FAILED)
        self.assertTrue(Cancellation.objects.get(registration=reg).was_paid)
        statut = self.client.get(f"{API}/registrations/{a}/status/").json()
        self.assertTrue(statut["cancelled"])
        self.assertFalse(statut["badge_available"])
        self.assertFalse(statut["receipt_available"])

    def test_annulation_impossible_deux_fois_apres_pointage_ou_debut(self):
        a, b = self.remplir()
        self.assertEqual(
            self.post(f"registrations/{a}/cancel/").status_code, 200)
        self.assertEqual(
            self.post(f"registrations/{a}/cancel/").status_code, 409)
        self.assertEqual(self.post(f"registrations/{a}/pay/").status_code, 409)
        reg_b = Registration.objects.get(reference=b)
        Attendance.objects.create(
            registration=reg_b, checked_by=self.organisateur)
        self.assertEqual(
            self.post(f"registrations/{b}/cancel/").status_code, 409)
        c = self.inscrire("c@test.dz", mode="ONLINE").json()["reference"]
        Event.objects.filter(pk=self.evenement.pk).update(
            start_date=timezone.now() - timedelta(hours=1)
        )
        self.assertEqual(
            self.post(f"registrations/{c}/cancel/").status_code, 409)

    def test_annulation_inconnue(self):
        r = self.post(
            "registrations/00000000-0000-0000-0000-000000000000/cancel/")
        self.assertEqual(r.status_code, 404)

    def test_les_annulations_disparaissent_des_listes(self):
        a, b = self.remplir()
        self.post(f"registrations/{a}/cancel/")
        self.client.force_login(self.organisateur)
        r = self.client.get(
            f"{API}/org/events/{self.evenement.pk}/registrations/").json()
        self.assertEqual(r["stats"]["registered"], 1)
        csv = self.client.get(
            f"{API}/org/events/{self.evenement.pk}/participants.csv")
        self.assertNotIn("Personne a", csv.content.decode("utf-8"))
        self.assertIn("Personne b", csv.content.decode("utf-8"))

    def test_suivi_organisateur_de_la_liste_d_attente(self):
        a, _ = self.remplir()
        self.attente("c@test.dz")
        self.attente("d@test.dz")
        self.post(f"registrations/{a}/cancel/")
        url = f"{API}/org/events/{self.evenement.pk}/waitlist/"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_login(self.autre)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.organisateur)
        d = self.client.get(url).json()
        self.assertEqual((d["capacity"], d["occupied"],
                         d["reserved"], d["free"]), (2, 1, 1, 0))
        self.assertEqual(d["waiting"], 1)
        self.assertEqual(d["cancellations"], 1)
        self.assertEqual([e["status"]
                         for e in d["entries"]], ["NOTIFIED", "WAITING"])

    def test_augmenter_la_capacite_notifie_la_liste_d_attente(self):
        self.remplir()
        self.attente("c@test.dz")
        EventConfig.objects.filter(
            event=self.evenement).update(capacity_onsite=3)
        self.client.force_login(self.organisateur)
        self.client.get(f"{API}/org/events/{self.evenement.pk}/waitlist/")
        self.assertIsNotNone(WaitingEntry.objects.get(
            email="c@test.dz").notified_at)

    # --- e-mails -------------------------------------------------------
    def test_email_de_confirmation_apres_paiement(self):
        a, _ = self.remplir()
        mail.outbox.clear()
        self.payer(a)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["a@test.dz"])
        self.assertIn(a, mail.outbox[0].body)

    def test_pas_d_email_de_confirmation_avant_paiement(self):
        mail.outbox.clear()
        self.inscrire("a@test.dz")
        self.assertEqual(len(mail.outbox), 0)

    # --- IN-06 : hebergement -----------------------------------------
    def hebergement(self, places=1):
        return Lodging.objects.create(event=self.evenement, name="Résidence A", places=places)

    def test_hebergement_reserve_aux_inscrits_payes_en_presentiel(self):
        h = self.hebergement()
        a, _ = self.remplir()
        url = f"registrations/{a}/lodging/"
        self.assertEqual(
            self.post(url, {"lodging_id": h.id}).status_code, 403)  # pas payé
        self.payer(a)
        d = self.post(url, {"lodging_id": h.id}).json()
        self.assertEqual(d["booking"]["name"], "Résidence A")
        self.assertEqual(d["options"][0]["available"], 0)
        en_ligne = self.inscrire(
            "l@test.dz", mode="ONLINE").json()["reference"]
        self.payer(en_ligne)
        self.assertEqual(
            self.post(f"registrations/{en_ligne}/lodging/",
                      {"lodging_id": h.id}).status_code, 403
        )

    def test_hebergement_respecte_le_quota(self):
        h = self.hebergement(places=1)
        a, b = self.remplir()
        self.payer(a)
        self.payer(b)
        self.assertEqual(self.post(
            f"registrations/{a}/lodging/", {"lodging_id": h.id}).status_code, 200)
        self.assertEqual(self.post(
            f"registrations/{b}/lodging/", {"lodging_id": h.id}).status_code, 409)
        # la meme personne peut confirmer sa reservation sans compter deux fois
        self.assertEqual(self.post(
            f"registrations/{a}/lodging/", {"lodging_id": h.id}).status_code, 200)
        self.assertEqual(LodgingBooking.objects.count(), 1)

    def test_hebergement_annulation_et_liberation(self):
        h = self.hebergement(places=1)
        a, b = self.remplir()
        self.payer(a)
        self.payer(b)
        self.post(f"registrations/{a}/lodging/", {"lodging_id": h.id})
        reponse = self.client.delete(f"{API}/registrations/{a}/lodging/")
        self.assertIsNone(reponse.json()["booking"])
        self.assertEqual(self.post(
            f"registrations/{b}/lodging/", {"lodging_id": h.id}).status_code, 200)
        # l'annulation de l'inscription libere aussi l'hebergement
        self.post(f"registrations/{b}/cancel/")
        self.assertEqual(LodgingBooking.objects.count(), 0)

    def test_hebergement_invalide(self):
        a, _ = self.remplir()
        self.payer(a)
        self.assertEqual(self.post(
            f"registrations/{a}/lodging/", {"lodging_id": 9999}).status_code, 400)
        self.assertEqual(
            self.post(f"registrations/{a}/lodging/", {"lodging_id": "x"}).status_code, 400)
        autre = Event.objects.create(
            title="Autre", slug="autre", event_type=Event.EventType.STUDY_DAY,
            organizer=self.organisateur, institution=self.evenement.institution,
        )
        h2 = Lodging.objects.create(event=autre, name="Ailleurs", places=5)
        self.assertEqual(self.post(
            f"registrations/{a}/lodging/", {"lodging_id": h2.id}).status_code, 400)

    def test_export_hebergements_pour_l_organisateur(self):
        h = self.hebergement()
        a, _ = self.remplir()
        self.payer(a)
        self.post(f"registrations/{a}/lodging/", {"lodging_id": h.id})
        url = f"{API}/org/events/{self.evenement.pk}/lodging.csv"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_login(self.organisateur)
        contenu = self.client.get(url).content.decode("utf-8")
        self.assertIn("Résidence A", contenu)
        self.assertIn("a@test.dz", contenu)

    # --- D-05 : rapport final et archive ----------------------------
    def test_rapport_final(self):
        a, b = self.remplir()
        self.payer(a)
        self.post(f"registrations/{b}/cancel/")
        url = f"{API}/org/events/{self.evenement.pk}/rapport-final.pdf"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_login(self.autre)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.organisateur)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        t = texte_pdf(r.content)
        for attendu in ("Bilan participatif", "Bilan financier", "Bilan scientifique",
                        "100 000", "3 000"):
            self.assertIn(attendu, t)
        self.assertIn("1 annulation", t)

    def test_archive_contient_les_documents_et_les_empreintes(self):
        self.remplir()
        url = f"{API}/org/events/{self.evenement.pk}/archive.zip"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_login(self.organisateur)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        z = zipfile.ZipFile(io.BytesIO(r.content))
        noms = set(z.namelist())
        self.assertTrue({"rapport-final.pdf", "liste-des-participants.pdf",
                         "liste-des-participants.csv", "metadonnees.json"} <= noms)
        meta = json.loads(z.read("metadonnees.json"))
        self.assertEqual(meta["inscriptions"], 2)
        self.assertEqual(set(meta["fichiers"]), noms - {"metadonnees.json"})
