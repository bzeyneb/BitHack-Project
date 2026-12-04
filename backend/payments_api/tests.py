import json
import os
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from accounts.models import Institution
from documents.models import Attendance
from events.models import Event
from registrations.models import Payment, Registration, RegistrationCategory

import uuid
from django.utils import timezone
from .models import RegistrationInfo

from .models import EventATS, EventConfig
import hashlib
import hmac

User = get_user_model()
MOT_DE_PASSE = "MotDePasseDeTest-2026"


def creer_evenement(organisateur, institution, slug, fin_dans_jours=10):
    debut = timezone.now() + timedelta(days=fin_dans_jours - 1)
    return Event.objects.create(
        title=f"Evenement {slug}",
        slug=slug,
        event_type=Event.EventType.STUDY_DAY,
        organizer=organisateur,
        institution=institution,
        start_date=debut,
        end_date=debut + timedelta(days=1),
    )


class BaseTest(TestCase):
    def setUp(self):
        cache.clear()
        self.organisateur = User.objects.create_user(
            "organisateur", password=MOT_DE_PASSE)
        self.institution = Institution.objects.create(
            name="Universite test", type=Institution.InstitutionType.UNIVERSITY
        )
        self.evenement = creer_evenement(
            self.organisateur, self.institution, "evt-1")
        self.autre_evenement = creer_evenement(
            self.organisateur, self.institution, "evt-2")
        self.categorie = RegistrationCategory.objects.create(
            event=self.evenement,
            name=RegistrationCategory.CategoryType.AUDITOR,
            price=3000,
        )

        groupe, _ = Group.objects.get_or_create(name="A3")
        self.ats = User.objects.create_user("ats_test", password=MOT_DE_PASSE)
        self.ats.groups.add(groupe)
        EventATS.objects.create(event=self.evenement, user=self.ats)

        self.ats_non_affecte = User.objects.create_user(
            "ats_autre", password=MOT_DE_PASSE)
        self.ats_non_affecte.groups.add(groupe)
        EventATS.objects.create(
            event=self.autre_evenement, user=self.ats_non_affecte)

    def post_json(self, url, data=None, **extra):
        return self.client.post(
            url, data=json.dumps(data or {}), content_type="application/json", **extra
        )

    def inscrire(self, email="a@test.dz", statut=Registration.PaymentStatus.PENDING):
        return Registration.objects.create(
            event=self.evenement,
            full_name="Participant Test",
            email=email,
            category=self.categorie,
            amount=self.categorie.price,
            payment_status=statut,
        )

    def jeton(self, username="ats_test"):
        r = self.post_json(
            "/api/payments/ats/login/", {"username": username,
                                         "password": MOT_DE_PASSE}
        )
        self.assertEqual(r.status_code, 200)
        return r.json()["token"]

    def en_tete(self, jeton):
        return {"HTTP_AUTHORIZATION": f"Bearer {jeton}"}


class InscriptionEtPaiementTests(BaseTest):
    def test_inscription_cree_une_inscription_en_attente(self):
        r = self.post_json(
            f"/api/payments/events/{self.evenement.id}/register/",
            {
                "full_name": "Nom Test",
                "email": "x@test.dz",
                "category_id": self.categorie.id,
                "consent": True,
            },
        )
        self.assertIn(r.status_code, (200, 201))
        reg = Registration.objects.get(email="x@test.dz")
        self.assertEqual(reg.payment_status,
                         Registration.PaymentStatus.PENDING)
        self.assertEqual(reg.amount, self.categorie.price)

    def test_email_deja_inscrit_refuse(self):
        self.inscrire(email="dup@test.dz")
        r = self.post_json(
            f"/api/payments/events/{self.evenement.id}/register/",
            {
                "full_name": "Autre",
                "email": "DUP@test.dz",
                "category_id": self.categorie.id,
                "consent": True,
            },
        )
        self.assertEqual(r.status_code, 409)

    def test_paiement_reussi_puis_idempotent(self):
        reg = self.inscrire()
        url = f"/api/payments/registrations/{reg.reference}/pay/"
        self.assertEqual(self.post_json(url).status_code, 200)
        reg.refresh_from_db()
        self.assertEqual(reg.payment_status, Registration.PaymentStatus.PAID)

        # 2e paiement : refuse, aucun doublon
        self.assertEqual(self.post_json(url).status_code, 409)
        self.assertEqual(
            Payment.objects.filter(
                registration=reg, status=Payment.Status.SUCCESS).count(), 1
        )

    def test_paiement_echoue_reste_en_attente_puis_reessai(self):
        reg = self.inscrire()
        url = f"/api/payments/registrations/{reg.reference}/pay/"
        self.post_json(url, {"outcome": "fail"})
        reg.refresh_from_db()
        self.assertEqual(reg.payment_status,
                         Registration.PaymentStatus.PENDING)
        self.assertEqual(Registration.objects.filter(
            email=reg.email).count(), 1)

        self.assertEqual(self.post_json(url).status_code, 200)
        reg.refresh_from_db()
        self.assertEqual(reg.payment_status, Registration.PaymentStatus.PAID)


class PointageTests(BaseTest):
    def url(self, reg):
        return f"/api/payments/registrations/{reg.reference}/check-in/"

    def test_sans_authentification_401(self):
        reg = self.inscrire(statut=Registration.PaymentStatus.PAID)
        self.assertEqual(self.post_json(self.url(reg)).status_code, 401)

    def test_jeton_invalide_401(self):
        reg = self.inscrire(statut=Registration.PaymentStatus.PAID)
        r = self.post_json(self.url(reg), **self.en_tete("jeton-bidon"))
        self.assertEqual(r.status_code, 401)

    def test_ats_non_affecte_403(self):
        reg = self.inscrire(statut=Registration.PaymentStatus.PAID)
        r = self.post_json(
            self.url(reg), **self.en_tete(self.jeton("ats_autre")))
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Attendance.objects.filter(registration=reg).exists())

    def test_inscrit_non_paye_403(self):
        reg = self.inscrire()
        r = self.post_json(self.url(reg), **self.en_tete(self.jeton()))
        self.assertEqual(r.status_code, 403)

    def test_pointage_valide_puis_deja_pointe(self):
        reg = self.inscrire(statut=Registration.PaymentStatus.PAID)
        en_tete = self.en_tete(self.jeton())

        r1 = self.post_json(self.url(reg), **en_tete)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json()["payment_status"], "PAID")
        self.assertFalse(r1.json()["already_checked_in"])

        r2 = self.post_json(self.url(reg), **en_tete)
        self.assertTrue(r2.json()["already_checked_in"])
        self.assertEqual(Attendance.objects.filter(
            registration=reg).count(), 1)

    def test_liste_des_inscrits_reservee_a_l_ats_affecte(self):
        url = f"/api/payments/ats/events/{self.evenement.id}/registrations/"
        self.assertEqual(self.client.get(url).status_code, 401)
        r = self.client.get(url, **self.en_tete(self.jeton("ats_autre")))
        self.assertEqual(r.status_code, 403)
        r = self.client.get(url, **self.en_tete(self.jeton()))
        self.assertEqual(r.status_code, 200)


class ConnexionAtsTests(BaseTest):
    def test_mauvais_mot_de_passe_401(self):
        r = self.post_json(
            "/api/payments/ats/login/", {"username": "ats_test",
                                         "password": "faux"}
        )
        self.assertEqual(r.status_code, 401)

    def test_compte_non_ats_refuse(self):
        r = self.post_json(
            "/api/payments/ats/login/",
            {"username": "organisateur", "password": MOT_DE_PASSE},
        )
        self.assertIn(r.status_code, (401, 403))

    def test_blocage_apres_10_echecs(self):
        for _ in range(10):
            self.post_json("/api/payments/ats/login/",
                           {"username": "ats_test", "password": "faux"})
        # meme avec le bon mot de passe, le compte est bloque
        r = self.post_json(
            "/api/payments/ats/login/", {"username": "ats_test",
                                         "password": MOT_DE_PASSE}
        )
        self.assertEqual(r.status_code, 429)


class AttestationTests(BaseTest):
    def url(self, reg):
        return f"/api/payments/registrations/{reg.reference}/certificate/"

    def test_refusee_si_non_pointe(self):
        reg = self.inscrire(statut=Registration.PaymentStatus.PAID)
        self.assertEqual(self.client.get(self.url(reg)).status_code, 403)

    def test_refusee_avant_la_fin_de_l_evenement(self):
        reg = self.inscrire(statut=Registration.PaymentStatus.PAID)
        Attendance.objects.create(registration=reg, checked_by=self.ats)
        with patch.dict(os.environ):
            os.environ.pop("ATTESTATION_APRES_FIN", None)
            self.assertEqual(self.client.get(self.url(reg)).status_code, 403)

    def test_delivree_apres_la_fin_de_l_evenement(self):
        self.evenement.start_date = timezone.now() - timedelta(days=3)
        self.evenement.end_date = timezone.now() - timedelta(days=2)
        self.evenement.save()
        reg = self.inscrire(statut=Registration.PaymentStatus.PAID)
        Attendance.objects.create(registration=reg, checked_by=self.ats)
        with patch.dict(os.environ):
            os.environ.pop("ATTESTATION_APRES_FIN", None)
            r = self.client.get(self.url(reg))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")


class WebhookTests(BaseTest):
    URL = "/api/payments/webhook/"
    SECRET = "secret-de-test"

    def envoyer(self, donnees, secret=SECRET, signature=None):
        corps = json.dumps(donnees)
        if signature is None:
            signature = hmac.new(
                self.SECRET.encode(), corps.encode(), hashlib.sha256
            ).hexdigest()
        with patch.dict(os.environ, {"PAYMENT_WEBHOOK_SECRET": secret}):
            return self.client.post(
                self.URL, data=corps, content_type="application/json",
                HTTP_X_SIGNATURE=signature,
            )

    def paiement_en_attente(self):
        reg = self.inscrire()
        return reg, Payment.objects.create(registration=reg, amount=reg.amount)

    def test_sans_secret_configure_503(self):
        with patch.dict(os.environ):
            os.environ.pop("PAYMENT_WEBHOOK_SECRET", None)
            r = self.post_json(self.URL, {"status": "SUCCESS"})
        self.assertEqual(r.status_code, 503)

    def test_signature_invalide_401(self):
        reg, p = self.paiement_en_attente()
        r = self.envoyer(
            {"transaction_ref": str(p.transaction_ref), "status": "SUCCESS"},
            signature="faux",
        )
        self.assertEqual(r.status_code, 401)
        reg.refresh_from_db()
        self.assertEqual(reg.payment_status,
                         Registration.PaymentStatus.PENDING)

    def test_transaction_inconnue_404(self):
        r = self.envoyer(
            {"transaction_ref": "00000000-0000-0000-0000-000000000000",
                "status": "SUCCESS"}
        )
        self.assertEqual(r.status_code, 404)

    def test_statut_invalide_400(self):
        reg, p = self.paiement_en_attente()
        r = self.envoyer({"transaction_ref": str(
            p.transaction_ref), "status": "???"})
        self.assertEqual(r.status_code, 400)

    def test_confirmation_puis_rappel_idempotent(self):
        reg, p = self.paiement_en_attente()
        donnees = {"transaction_ref": str(
            p.transaction_ref), "status": "SUCCESS"}

        r1 = self.envoyer(donnees)
        self.assertEqual(r1.status_code, 200)
        self.assertFalse(r1.json()["already_processed"])
        reg.refresh_from_db()
        self.assertEqual(reg.payment_status, Registration.PaymentStatus.PAID)

        # la passerelle rappelle : rien ne change
        r2 = self.envoyer(donnees)
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.json()["already_processed"])
        self.assertEqual(
            Payment.objects.filter(
                registration=reg, status=Payment.Status.SUCCESS).count(), 1
        )

    def test_echec_laisse_l_inscription_en_attente(self):
        reg, p = self.paiement_en_attente()
        self.envoyer({"transaction_ref": str(
            p.transaction_ref), "status": "FAILED"})
        p.refresh_from_db()
        reg.refresh_from_db()
        self.assertEqual(p.status, Payment.Status.FAILED)
        self.assertEqual(reg.payment_status,
                         Registration.PaymentStatus.PENDING)

    def test_confirmation_tardive_apres_echec(self):
        reg, p = self.paiement_en_attente()
        ref = str(p.transaction_ref)
        self.envoyer({"transaction_ref": ref, "status": "FAILED"})
        self.envoyer({"transaction_ref": ref, "status": "SUCCESS"})
        reg.refresh_from_db()
        self.assertEqual(reg.payment_status, Registration.PaymentStatus.PAID)


class ConsultationOrganisateurTests(BaseTest):
    def url(self, evenement=None):
        evenement = evenement or self.evenement
        return f"/api/payments/org/events/{evenement.id}/registrations/"

    def utilisateur(self, nom, groupe):
        u = User.objects.create_user(nom, password=MOT_DE_PASSE)
        g, _ = Group.objects.get_or_create(name=groupe)
        u.groups.add(g)
        return u

    def test_sans_session_401(self):
        self.assertEqual(self.client.get(self.url()).status_code, 401)

    def test_utilisateur_sans_role_403(self):
        self.client.force_login(self.utilisateur("etudiant", "A1"))
        self.assertEqual(self.client.get(self.url()).status_code, 403)

    def test_organisateur_voit_ses_inscrits(self):
        self.inscrire(statut=Registration.PaymentStatus.PAID)
        g, _ = Group.objects.get_or_create(name="A2")
        self.organisateur.groups.add(g)
        self.client.force_login(self.organisateur)

        r = self.client.get(self.url())
        self.assertEqual(r.status_code, 200)
        donnees = r.json()
        self.assertEqual(donnees["stats"]["registered"], 1)
        self.assertEqual(donnees["stats"]["paid"], 1)
        # la reference donne acces au recu et au badge : elle n'est pas exposee
        self.assertNotIn("reference", donnees["registrations"][0])

    def test_organisateur_d_un_autre_evenement_403(self):
        autre = self.utilisateur("organisateur2", "A2")
        self.client.force_login(autre)
        self.assertEqual(self.client.get(self.url()).status_code, 403)

    def test_directeur_labo_n4_proprietaire_autorise(self):
        g, _ = Group.objects.get_or_create(name="N4")
        self.organisateur.groups.add(g)
        self.client.force_login(self.organisateur)
        self.assertEqual(self.client.get(self.url()).status_code, 200)

    def test_niveaux_n1_a_n3_en_lecture_seule(self):
        for nom, groupe in (("n1", "N1"), ("n2", "N2"), ("n3", "N3")):
            self.client.force_login(self.utilisateur(nom, groupe))
            self.assertEqual(self.client.get(self.url()).status_code, 200)

    def test_methode_post_refusee(self):
        self.client.force_login(self.utilisateur("n2", "N2"))
        self.assertEqual(self.client.post(self.url()).status_code, 405)

    def test_evenement_inconnu_404(self):
        self.client.force_login(self.utilisateur("n3", "N3"))
        r = self.client.get("/api/payments/org/events/99999/registrations/")
        self.assertEqual(r.status_code, 404)


class RegleInscriptionTests(BaseTest):
    def inscrire_via_api(self, email="n@test.dz", **extra):
        donnees = {
            "full_name": "Nom Test",
            "email": email,
            "category_id": self.categorie.id,
            "consent": True,
        }
        donnees.update(extra)
        return self.post_json(
            f"/api/payments/events/{self.evenement.id}/register/", donnees
        )

    def test_consentement_obligatoire(self):
        r = self.inscrire_via_api(consent=False)
        self.assertEqual(r.status_code, 400)
        r = self.post_json(
            f"/api/payments/events/{self.evenement.id}/register/",
            {"full_name": "Sans", "email": "s@test.dz",
                "category_id": self.categorie.id},
        )
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Registration.objects.filter(
            email="s@test.dz").exists())

    def test_mode_invalide(self):
        self.assertEqual(self.inscrire_via_api(
            mode="TELEPATHIE").status_code, 400)

    def test_consentement_et_mode_enregistres(self):
        r = self.inscrire_via_api(email="en-ligne@test.dz", mode="ONLINE")
        self.assertEqual(r.status_code, 201)
        info = Registration.objects.get(email="en-ligne@test.dz").info
        self.assertEqual(info.mode, "ONLINE")
        self.assertIsNotNone(info.consent_at)
        self.assertIsNotNone(info.personal_token)

    def test_capacite_presentiel_atteinte(self):
        EventConfig.objects.create(event=self.evenement, capacity_onsite=2)
        self.assertEqual(self.inscrire_via_api(
            email="a1@test.dz").status_code, 201)
        self.assertEqual(self.inscrire_via_api(
            email="a2@test.dz").status_code, 201)
        r = self.inscrire_via_api(email="a3@test.dz")
        self.assertEqual(r.status_code, 409)
        self.assertFalse(Registration.objects.filter(
            email="a3@test.dz").exists())

    def test_capacite_n_empeche_pas_l_inscription_en_ligne(self):
        EventConfig.objects.create(event=self.evenement, capacity_onsite=1)
        self.assertEqual(self.inscrire_via_api(
            email="p1@test.dz").status_code, 201)
        self.assertEqual(self.inscrire_via_api(
            email="p2@test.dz").status_code, 409)
        r = self.inscrire_via_api(email="o1@test.dz", mode="ONLINE")
        self.assertEqual(r.status_code, 201)

    def test_inscriptions_anterieures_comptent_dans_la_capacite(self):
        self.inscrire(email="ancienne@test.dz")  # sans RegistrationInfo
        EventConfig.objects.create(event=self.evenement, capacity_onsite=1)
        self.assertEqual(self.inscrire_via_api(
            email="x1@test.dz").status_code, 409)

    def test_sans_configuration_pas_de_limite(self):
        for i in range(3):
            r = self.inscrire_via_api(email=f"l{i}@test.dz")
            self.assertEqual(r.status_code, 201)


class BenevoleTests(BaseTest):
    def benevole(self, nom="benevole", affecte=True):
        u = User.objects.create_user(nom, password=MOT_DE_PASSE)
        groupe, _ = Group.objects.get_or_create(name="A1")
        u.groups.add(groupe)
        if affecte:
            EventATS.objects.create(event=self.evenement, user=u)
        return u

    def test_benevole_affecte_se_connecte_et_pointe(self):
        benevole = self.benevole()
        reg = self.inscrire(statut=Registration.PaymentStatus.PAID)
        jeton = self.jeton("benevole")

        r = self.post_json(
            f"/api/payments/registrations/{reg.reference}/check-in/",
            **self.en_tete(jeton),
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Attendance.objects.get(
            registration=reg).checked_by, benevole)

    def test_etudiant_non_affecte_ne_peut_pas_se_connecter(self):
        self.benevole(affecte=False)
        r = self.post_json(
            "/api/payments/ats/login/",
            {"username": "benevole", "password": MOT_DE_PASSE},
        )
        self.assertEqual(r.status_code, 401)

    def test_benevole_ne_pointe_pas_un_autre_evenement(self):
        self.benevole()
        autre = Registration.objects.create(
            event=self.autre_evenement,
            full_name="Autre Evenement",
            email="autre@test.dz",
            category=self.categorie,
            amount=self.categorie.price,
            payment_status=Registration.PaymentStatus.PAID,
        )
        r = self.post_json(
            f"/api/payments/registrations/{autre.reference}/check-in/",
            **self.en_tete(self.jeton("benevole")),
        )
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Attendance.objects.filter(
            registration=autre).exists())


class LienEnLigneTests(BaseTest):
    def en_ligne(self, statut=Registration.PaymentStatus.PAID, mode=None):
        reg = self.inscrire(statut=statut)
        info = RegistrationInfo.objects.create(
            registration=reg,
            mode=mode or RegistrationInfo.Mode.ONLINE,
            consent_at=timezone.now(),
        )
        return reg, info

    def test_connexion_vaut_pointage_et_reste_unique(self):
        reg, info = self.en_ligne()
        url = f"/api/payments/join/{info.personal_token}/"

        r1 = self.post_json(url)
        self.assertEqual(r1.status_code, 200)
        self.assertFalse(r1.json()["already_joined"])

        r2 = self.post_json(url)
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.json()["already_joined"])
        self.assertEqual(Attendance.objects.filter(
            registration=reg).count(), 1)

    def test_lien_inconnu(self):
        r = self.post_json(f"/api/payments/join/{uuid.uuid4()}/")
        self.assertEqual(r.status_code, 404)

    def test_paiement_non_confirme(self):
        reg, info = self.en_ligne(statut=Registration.PaymentStatus.PENDING)
        r = self.post_json(f"/api/payments/join/{info.personal_token}/")
        self.assertEqual(r.status_code, 402)
        self.assertFalse(Attendance.objects.filter(registration=reg).exists())

    def test_inscription_presentiel_refusee(self):
        reg, info = self.en_ligne(mode=RegistrationInfo.Mode.ONSITE)
        r = self.post_json(f"/api/payments/join/{info.personal_token}/")
        self.assertEqual(r.status_code, 400)
