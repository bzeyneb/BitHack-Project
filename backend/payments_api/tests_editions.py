import io
import os
from unittest import mock
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from pypdf import PdfReader

from accounts.models import Institution
from documents.models import Attendance
from events.models import Event, Theme
from registrations.models import Registration, RegistrationCategory
from submissions.models import Submission, SubmissionAuthor

from .models import RegistrationInfo

User = get_user_model()
MDP = "MotDePasseSolide-2026"


def texte_pdf(reponse):
    lecteur = PdfReader(io.BytesIO(reponse.content))
    return "\n".join(page.extract_text() for page in lecteur.pages)


class EditionsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.organisateur = User.objects.create_user("organisateur", password=MDP)
        self.organisateur.groups.add(Group.objects.get_or_create(name="A2")[0])
        self.autre = User.objects.create_user("autre_org", password=MDP)
        self.autre.groups.add(Group.objects.get_or_create(name="A2")[0])
        self.doyen = User.objects.create_user("doyen", password=MDP)
        self.doyen.groups.add(Group.objects.get_or_create(name="N2")[0])
        self.etudiant = User.objects.create_user("etudiant", password=MDP)
        self.etudiant.groups.add(Group.objects.get_or_create(name="A1")[0])

        self.institution = Institution.objects.create(
            name="Université Test", type=Institution.InstitutionType.UNIVERSITY
        )
        maintenant = timezone.now()
        self.evenement = Event.objects.create(
            title="Journée d'étude test",
            slug="journee-etude-test",
            event_type=Event.EventType.STUDY_DAY,
            organizer=self.organisateur,
            institution=self.institution,
            location="Amphi A",
            start_date=maintenant,
            end_date=maintenant + timedelta(days=1),
        )
        self.theme = Theme.objects.create(event=self.evenement, name="Cybersécurité")
        self.cat_aud = RegistrationCategory.objects.create(
            event=self.evenement, name="AUDITOR", price=3000
        )
        self.cat_com = RegistrationCategory.objects.create(
            event=self.evenement, name="PRESENTER", price=5000
        )

    def inscrire(self, nom, email, categorie, paye=True, mode=None, present=False):
        reg = Registration.objects.create(
            event=self.evenement, full_name=nom, email=email,
            category=categorie, amount=categorie.price,
            payment_status=(
                Registration.PaymentStatus.PAID if paye
                else Registration.PaymentStatus.PENDING
            ),
        )
        if mode:
            RegistrationInfo.objects.create(
                registration=reg, mode=mode, consent_at=timezone.now()
            )
        if present:
            Attendance.objects.create(registration=reg, checked_by=self.organisateur)
        return reg

    def communication(self, titre, email_auteur, decision="ACCEPTED"):
        s = Submission.objects.create(
            event=self.evenement, theme=self.theme, submitted_by=self.organisateur,
            title=titre, abstract="Résumé de test.\nDeuxième ligne.", keywords="a, b",
            original_file="submissions/original/test.pdf",
            anonymous_file="submissions/anonymous/test.pdf",
            decision=decision,
            decided_by=self.organisateur if decision != "PENDING" else None,
            decided_at=timezone.now() if decision != "PENDING" else None,
        )
        SubmissionAuthor.objects.create(
            submission=s, full_name="Auteur " + titre, email=email_auteur,
            institution=self.institution, author_order=1,
        )
        return s

    def url(self, fin):
        return f"/api/payments/org/events/{self.evenement.pk}/{fin}"

    # --- acces ---------------------------------------------------
    def test_acces_anonyme_refuse(self):
        for fin in ("editions/", "participants.pdf", "participants.csv",
                    "emargement.pdf", "abstracts.pdf"):
            self.assertEqual(self.client.get(self.url(fin)).status_code, 401, fin)

    def test_etudiant_refuse(self):
        self.client.force_login(self.etudiant)
        self.assertEqual(self.client.get(self.url("participants.pdf")).status_code, 403)

    def test_autre_organisateur_refuse(self):
        self.client.force_login(self.autre)
        self.assertEqual(self.client.get(self.url("participants.csv")).status_code, 403)

    def test_doyen_peut_lire(self):
        self.client.force_login(self.doyen)
        self.assertEqual(self.client.get(self.url("participants.pdf")).status_code, 200)

    def test_evenement_inconnu(self):
        self.client.force_login(self.organisateur)
        r = self.client.get("/api/payments/org/events/99999/participants.pdf")
        self.assertEqual(r.status_code, 404)

    # --- D-04 ----------------------------------------------------
    def test_liste_pdf_par_categorie(self):
        self.inscrire("Alice Auditrice", "alice@test.dz", self.cat_aud, present=True)
        self.inscrire("Karim Communicant", "karim@test.dz", self.cat_com, paye=False)
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url("participants.pdf"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        texte = texte_pdf(r)
        self.assertIn("LISTE DES PARTICIPANTS", texte)
        self.assertIn("Auditeur (1)", texte)
        self.assertIn("Communicant (1)", texte)
        self.assertIn("Alice Auditrice", texte)
        self.assertIn("Présent", texte)
        self.assertIn("En attente", texte)

    def test_liste_pdf_vide(self):
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url("participants.pdf"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("Aucun participant", texte_pdf(r))

    def test_pdf_echappe_les_caracteres_speciaux(self):
        self.inscrire("<b>Eve</b> & Co", "eve@test.dz", self.cat_aud)
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url("participants.pdf"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("<b>Eve</b> & Co", texte_pdf(r))

    def test_csv_et_neutralisation_des_formules(self):
        self.inscrire("=cmd|'/c calc'!A1", "hack@test.dz", self.cat_aud)
        self.inscrire("Bob En Ligne", "bob@test.dz", self.cat_aud,
                      mode=RegistrationInfo.Mode.ONLINE)
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url("participants.csv"))
        self.assertEqual(r.status_code, 200)
        contenu = r.content.decode("utf-8-sig")
        self.assertIn("Catégorie;Nom;Email;Mode;Paiement;Présence", contenu)
        self.assertIn("'=cmd", contenu)
        self.assertNotIn(";=cmd", contenu)
        self.assertIn("Bob En Ligne;bob@test.dz;En ligne", contenu)

    def test_emargement_presentiel_paye_seulement(self):
        self.inscrire("Presente Payee", "p1@test.dz", self.cat_aud)
        self.inscrire("Presente Impayee", "p2@test.dz", self.cat_aud, paye=False)
        self.inscrire("En Ligne Payee", "p3@test.dz", self.cat_aud,
                      mode=RegistrationInfo.Mode.ONLINE)
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url("emargement.pdf"))
        self.assertEqual(r.status_code, 200)
        texte = texte_pdf(r)
        self.assertIn("Presente Payee", texte)
        self.assertNotIn("Presente Impayee", texte)
        self.assertNotIn("En Ligne Payee", texte)
        self.assertIn("Signature", texte)

    # --- D-02 ----------------------------------------------------
    def test_livre_resumes_applique_rg08(self):
        self.inscrire("Auteur Payant", "payant@test.dz", self.cat_com)
        self.inscrire("Auteur Impaye", "impaye@test.dz", self.cat_com, paye=False)
        self.communication("Titre retenu", "payant@test.dz")
        self.communication("Titre sans paiement", "impaye@test.dz")
        self.communication("Titre non inscrit", "inconnu@test.dz")
        self.communication("Titre refuse", "payant@test.dz", decision="REJECTED")
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url("abstracts.pdf"))
        self.assertEqual(r.status_code, 200)
        texte = texte_pdf(r)
        self.assertIn("LIVRE DES RÉSUMÉS", texte)
        self.assertIn("Titre retenu", texte)
        self.assertIn("Cybersécurité", texte)
        self.assertIn("Université Test", texte)
        self.assertNotIn("Titre sans paiement", texte)
        self.assertNotIn("Titre non inscrit", texte)
        self.assertNotIn("Titre refuse", texte)
        # RG-12 : l'adresse e-mail des auteurs n'est jamais publiee
        self.assertNotIn("payant@test.dz", texte)

    def test_livre_resumes_sans_communication(self):
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url("abstracts.pdf"))
        self.assertEqual(r.status_code, 404)

    def test_resume_des_editions(self):
        self.inscrire("Alice", "alice@test.dz", self.cat_com, present=True)
        self.communication("Titre retenu", "alice@test.dz")
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url("editions/"))
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(
            (d["participants"], d["paid"], d["present"], d["communications"]),
            (1, 1, 1, 1),
        )


    # --- evenement sans date de fin : aucune erreur 500 -----------
    @mock.patch.dict(os.environ, {"ATTESTATION_APRES_FIN": "true"})
    def test_statut_et_attestation_sans_date_de_fin(self):
        Event.objects.filter(pk=self.evenement.pk).update(start_date=None, end_date=None)
        reg = self.inscrire("Sans Date", "sd@test.dz", self.cat_aud, present=True)
        r = self.client.get(f"/api/payments/registrations/{reg.reference}/status/")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()["event_end"])
        self.assertFalse(r.json()["certificate_available"])
        r = self.client.get(f"/api/payments/registrations/{reg.reference}/certificate/")
        self.assertEqual(r.status_code, 403)

    def test_editions_sans_dates(self):
        Event.objects.filter(pk=self.evenement.pk).update(start_date=None, end_date=None)
        self.inscrire("Sans Date", "sd@test.dz", self.cat_aud)
        self.client.force_login(self.organisateur)
        self.assertEqual(self.client.get(self.url("participants.pdf")).status_code, 200)
