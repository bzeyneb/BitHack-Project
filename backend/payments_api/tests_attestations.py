import io
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from pypdf import PdfReader

from accounts.models import Institution
from events.models import CommitteeMember, Event, Theme
from submissions.models import ReviewAssignment, Submission

from .models import Attestation, OrganizationMember

User = get_user_model()
MDP = "MotDePasseSolide-2026"


def texte_pdf(reponse):
    lecteur = PdfReader(io.BytesIO(reponse.content))
    return "\n".join(page.extract_text() for page in lecteur.pages)


class AttestationsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.organisateur = User.objects.create_user(
            "organisateur", password=MDP)
        self.organisateur.groups.add(Group.objects.get_or_create(name="A2")[0])
        self.autre = User.objects.create_user("autre_org", password=MDP)
        self.autre.groups.add(Group.objects.get_or_create(name="A2")[0])
        self.etudiant = User.objects.create_user("etudiant", password=MDP)
        self.etudiant.groups.add(Group.objects.get_or_create(name="A1")[0])

        self.institution = Institution.objects.create(
            name="Université Test", type=Institution.InstitutionType.UNIVERSITY
        )
        maintenant = timezone.now()
        self.evenement = Event.objects.create(
            title="Journée d'étude test", slug="journee-etude-test",
            event_type=Event.EventType.STUDY_DAY, organizer=self.organisateur,
            institution=self.institution, start_date=maintenant,
            end_date=maintenant + timedelta(days=1),
        )
        self.theme = Theme.objects.create(
            event=self.evenement, name="Sécurité")

    def evaluateur(self, username, statuts):
        user = User.objects.create_user(
            username, password=MDP, first_name=username.capitalize(), last_name="Expert"
        )
        membre = CommitteeMember.objects.create(
            event=self.evenement, user=user, affiliation=self.institution,
            role=CommitteeMember.Role.REVIEWER,
        )
        for i, statut in enumerate(statuts):
            s = Submission.objects.create(
                event=self.evenement, theme=self.theme, submitted_by=self.organisateur,
                title=f"{username} {i}", abstract="r", keywords="k",
                original_file="submissions/original/t.pdf",
                anonymous_file="submissions/anonymous/t.pdf",
            )
            ReviewAssignment.objects.create(
                submission=s, reviewer=membre, status=statut,
                deadline=timezone.now() + timedelta(days=15),
            )
        return membre

    def url(self, fin):
        return f"/api/payments/org/events/{self.evenement.pk}/{fin}"

    # --- acces ---------------------------------------------------
    def test_acces_anonyme_et_non_organisateur_refuses(self):
        self.assertEqual(self.client.get(
            self.url("attestations/")).status_code, 401)
        self.client.force_login(self.etudiant)
        self.assertEqual(self.client.get(
            self.url("attestations/")).status_code, 403)
        self.client.force_login(self.autre)
        self.assertEqual(self.client.get(
            self.url("attestations/")).status_code, 403)

    # --- eligibilite ---------------------------------------------
    def test_evaluateur_eligible_seulement_si_tout_rendu(self):
        complet = self.evaluateur("alice", ["COMPLETED", "COMPLETED"])
        self.evaluateur("bob", ["COMPLETED", "IN_PROGRESS"])
        self.evaluateur("carla", [])
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url("attestations/"))
        self.assertEqual(r.status_code, 200)
        noms = [a["name"] for a in r.json()["attestations"]]
        self.assertEqual(noms, ["Alice Expert"])
        self.assertEqual(r.json()["attestations"][0]["ref_id"], complet.pk)

    def test_membres_declares_par_l_organisateur(self):
        OrganizationMember.objects.create(
            event=self.evenement, full_name="Sofia Logistique",
            role=OrganizationMember.Role.LOGISTICS,
        )
        OrganizationMember.objects.create(
            event=self.evenement, full_name="Yanis Benevole",
            role=OrganizationMember.Role.VOLUNTEER,
        )
        self.client.force_login(self.organisateur)
        items = self.client.get(
            self.url("attestations/")).json()["attestations"]
        types = {a["name"]: a["kind"] for a in items}
        self.assertEqual(types["Sofia Logistique"], "ORGANIZER")
        self.assertEqual(types["Yanis Benevole"], "VOLUNTEER")

    # --- PDF et verification -------------------------------------
    def test_pdf_evaluateur_et_verification_publique(self):
        membre = self.evaluateur("alice", ["COMPLETED", "COMPLETED"])
        self.client.force_login(self.organisateur)
        r = self.client.get(
            self.url(f"attestations/EVALUATOR/{membre.pk}.pdf"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        texte = texte_pdf(r)
        self.assertIn("ATTESTATION D'ÉVALUATION", texte)
        self.assertIn("Alice Expert", texte)
        self.assertIn("2 évaluations", texte)

        att = Attestation.objects.get()
        self.client.logout()
        v = self.client.get(f"/api/payments/attestations/{att.code}/verify/")
        self.assertEqual(v.status_code, 200)
        d = v.json()
        self.assertTrue(d["valid"])
        self.assertEqual(d["full_name"], "Alice Expert")
        self.assertEqual(d["kind"], "EVALUATOR")

    def test_pdf_benevole_et_code_stable(self):
        m = OrganizationMember.objects.create(
            event=self.evenement, full_name="Yanis Benevole",
            role=OrganizationMember.Role.VOLUNTEER,
        )
        self.client.force_login(self.organisateur)
        chemin = self.url(f"attestations/VOLUNTEER/{m.pk}.pdf")
        r1 = self.client.get(chemin)
        self.assertIn("ATTESTATION DE BÉNÉVOLAT", texte_pdf(r1))
        self.client.get(chemin)
        # meme code a chaque telechargement
        self.assertEqual(Attestation.objects.count(), 1)

    def test_pdf_comite_organisation(self):
        m = OrganizationMember.objects.create(
            event=self.evenement, full_name="Samir Tresorier",
            role=OrganizationMember.Role.TREASURER,
        )
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url(f"attestations/ORGANIZER/{m.pk}.pdf"))
        texte = texte_pdf(r)
        self.assertIn("COMITÉ D'ORGANISATION", texte)
        self.assertIn("Samir Tresorier", texte)

    def test_nom_tres_long_ne_plante_pas(self):
        m = OrganizationMember.objects.create(
            event=self.evenement, full_name="Prénom Nom " * 12,
            role=OrganizationMember.Role.VOLUNTEER,
        )
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url(f"attestations/VOLUNTEER/{m.pk}.pdf"))
        self.assertEqual(r.status_code, 200)

    def test_personne_non_eligible_ou_inconnue(self):
        incomplet = self.evaluateur("bob", ["COMPLETED", "IN_PROGRESS"])
        self.client.force_login(self.organisateur)
        r = self.client.get(
            self.url(f"attestations/EVALUATOR/{incomplet.pk}.pdf"))
        self.assertEqual(r.status_code, 404)
        self.assertEqual(Attestation.objects.count(), 0)
        r = self.client.get(self.url("attestations/VOLUNTEER/9999.pdf"))
        self.assertEqual(r.status_code, 404)
        r = self.client.get(self.url("attestations/N_IMPORTE_QUOI/1.pdf"))
        self.assertEqual(r.status_code, 404)

    def test_membre_d_un_autre_evenement_refuse(self):
        autre_evt = Event.objects.create(
            title="Autre", slug="autre", event_type=Event.EventType.STUDY_DAY,
            organizer=self.organisateur, institution=self.institution,
            start_date=timezone.now(), end_date=timezone.now() + timedelta(days=1),
        )
        m = OrganizationMember.objects.create(
            event=autre_evt, full_name="Ailleurs", role=OrganizationMember.Role.VOLUNTEER
        )
        self.client.force_login(self.organisateur)
        r = self.client.get(self.url(f"attestations/VOLUNTEER/{m.pk}.pdf"))
        self.assertEqual(r.status_code, 404)

    def test_attestation_revoquee(self):
        m = OrganizationMember.objects.create(
            event=self.evenement, full_name="Yanis Benevole",
            role=OrganizationMember.Role.VOLUNTEER,
        )
        self.client.force_login(self.organisateur)
        chemin = self.url(f"attestations/VOLUNTEER/{m.pk}.pdf")
        self.client.get(chemin)
        att = Attestation.objects.get()
        att.is_revoked = True
        att.save()
        self.assertEqual(self.client.get(chemin).status_code, 403)
        self.client.logout()
        d = self.client.get(
            f"/api/payments/attestations/{att.code}/verify/").json()
        self.assertFalse(d["valid"])

    def test_verification_code_inconnu(self):
        import uuid
        r = self.client.get(
            f"/api/payments/attestations/{uuid.uuid4()}/verify/")
        self.assertEqual(r.status_code, 404)
        self.assertFalse(r.json()["valid"])

    def test_attestation_de_communication(self):
        from documents.models import Attendance
        from registrations.models import Registration, RegistrationCategory
        from submissions.models import SubmissionAuthor

        categorie = RegistrationCategory.objects.create(
            event=self.evenement, name="PRESENTER", price=5000
        )
        soumission = Submission.objects.create(
            event=self.evenement, theme=self.theme, submitted_by=self.organisateur,
            title="Chiffrement léger pour objets connectés", abstract="r", keywords="k",
            original_file="submissions/original/t.pdf",
            anonymous_file="submissions/anonymous/t.pdf",
            decision="ACCEPTED", decided_by=self.organisateur, decided_at=timezone.now(),
        )
        auteur = SubmissionAuthor.objects.create(
            submission=soumission, full_name="Amina Benali", email="amina@test.dz",
            institution=self.institution, author_order=1,
        )
        reg = Registration.objects.create(
            event=self.evenement, full_name="Amina Benali", email="amina@test.dz",
            category=categorie, amount=5000,
            payment_status=Registration.PaymentStatus.PAID,
        )
        self.client.force_login(self.organisateur)

        # inscrite et payée, mais pas encore pointée : pas d'attestation
        liste = self.client.get(
            self.url("attestations/")).json()["attestations"]
        self.assertEqual([a for a in liste if a["kind"] == "PRESENTER"], [])

        # pointée présente : l'attestation est proposée
        Attendance.objects.create(
            registration=reg, checked_by=self.organisateur)
        liste = self.client.get(
            self.url("attestations/")).json()["attestations"]
        communicants = [a for a in liste if a["kind"] == "PRESENTER"]
        self.assertEqual(len(communicants), 1)
        self.assertEqual(communicants[0]["name"], "Amina Benali")

        r = self.client.get(
            self.url(f"attestations/PRESENTER/{auteur.pk}.pdf"))
        self.assertEqual(r.status_code, 200)
        texte = texte_pdf(r)
        self.assertIn("ATTESTATION DE COMMUNICATION", texte)
        self.assertIn("Amina Benali", texte)
        self.assertIn("Chiffrement léger", texte)

        self.client.logout()
        att = Attestation.objects.get(kind="PRESENTER")
        d = self.client.get(
            f"/api/payments/attestations/{att.code}/verify/").json()
        self.assertTrue(d["valid"])
        self.assertEqual(d["kind"], "PRESENTER")
