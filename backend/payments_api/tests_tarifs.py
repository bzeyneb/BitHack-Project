import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from accounts.models import Institution
from events.models import Event
from registrations.models import Payment, Registration, RegistrationCategory

from .models import CategoryOnlinePrice, RegistrationInfo

User = get_user_model()


class TarifsTests(TestCase):
    def setUp(self):
        cache.clear()
        organisateur = User.objects.create_user("organisateur", password="MotDePasseSolide-2026")
        institution = Institution.objects.create(
            name="Université Test", type=Institution.InstitutionType.UNIVERSITY
        )
        self.evenement = Event.objects.create(
            title="Journée d'étude test", slug="journee-etude-test",
            event_type=Event.EventType.STUDY_DAY, organizer=organisateur,
            institution=institution, start_date=timezone.now(),
            end_date=timezone.now() + timedelta(days=1),
        )
        self.payant = RegistrationCategory.objects.create(
            event=self.evenement, name="AUDITOR", price=3000
        )
        self.gratuit = RegistrationCategory.objects.create(
            event=self.evenement, name="STUDENT", price=0
        )

    def inscrire(self, categorie, mode, email):
        return self.client.post(
            f"/api/payments/events/{self.evenement.pk}/register/",
            data=json.dumps({
                "full_name": "Test Tarif", "email": email,
                "category_id": categorie.pk, "mode": mode, "consent": True,
            }),
            content_type="application/json",
        )

    def test_categories_exposent_les_deux_tarifs(self):
        CategoryOnlinePrice.objects.create(category=self.payant, price=1500)
        r = self.client.get(f"/api/payments/events/{self.evenement.pk}/categories/")
        par_nom = {c["name"]: c for c in r.json()}
        self.assertEqual(par_nom["AUDITOR"]["price"], "3000.00")
        self.assertEqual(par_nom["AUDITOR"]["online_price"], "1500.00")

    def test_sans_tarif_en_ligne_le_tarif_est_identique(self):
        r = self.client.get(f"/api/payments/events/{self.evenement.pk}/categories/")
        auditeur = next(c for c in r.json() if c["name"] == "AUDITOR")
        self.assertEqual(auditeur["online_price"], auditeur["price"])

    def test_montant_facture_selon_le_mode(self):
        CategoryOnlinePrice.objects.create(category=self.payant, price=1500)
        presentiel = self.inscrire(self.payant, "ONSITE", "p@test.dz")
        en_ligne = self.inscrire(self.payant, "ONLINE", "l@test.dz")
        self.assertEqual(presentiel.json()["amount"], "3000.00")
        self.assertEqual(en_ligne.json()["amount"], "1500.00")
        reg = Registration.objects.get(reference=en_ligne.json()["reference"])
        self.assertEqual(str(reg.amount), "1500.00")

    def test_le_client_ne_peut_pas_imposer_un_tarif(self):
        r = self.client.post(
            f"/api/payments/events/{self.evenement.pk}/register/",
            data=json.dumps({
                "full_name": "Pirate", "email": "pirate@test.dz",
                "category_id": self.payant.pk, "mode": "ONSITE",
                "consent": True, "amount": "1", "price": "1",
            }),
            content_type="application/json",
        )
        self.assertEqual(r.json()["amount"], "3000.00")

    def test_inscription_gratuite_confirmee_sans_paiement(self):
        r = self.inscrire(self.gratuit, "ONSITE", "gratuit@test.dz")
        self.assertEqual(r.status_code, 201)
        d = r.json()
        self.assertEqual(d["payment_status"], "PAID")
        self.assertEqual(d["amount"], "0.00")
        reg = Registration.objects.get(reference=d["reference"])
        self.assertEqual(reg.payments.filter(status=Payment.Status.SUCCESS).count(), 1)
        # recu et badge disponibles
        recu = self.client.get(f"/api/payments/registrations/{d['reference']}/receipt/")
        self.assertEqual(recu.status_code, 200)
        badge = self.client.get(f"/api/payments/registrations/{d['reference']}/badge/")
        self.assertEqual(badge.status_code, 200)

    def test_inscription_gratuite_en_ligne_donne_le_lien_personnel(self):
        r = self.inscrire(self.gratuit, "ONLINE", "gratuit-ligne@test.dz")
        d = r.json()
        self.assertEqual(d["payment_status"], "PAID")
        info = RegistrationInfo.objects.get(registration__reference=d["reference"])
        self.assertEqual(d["personal_token"], str(info.personal_token))
        j = self.client.post(f"/api/payments/join/{info.personal_token}/")
        self.assertEqual(j.status_code, 200)

    def test_paiement_d_une_inscription_deja_payee_refuse(self):
        d = self.inscrire(self.gratuit, "ONSITE", "g2@test.dz").json()
        r = self.client.post(
            f"/api/payments/registrations/{d['reference']}/pay/",
            data="{}", content_type="application/json",
        )
        self.assertEqual(r.status_code, 409)

    def test_inscription_payante_reste_en_attente(self):
        d = self.inscrire(self.payant, "ONSITE", "payant@test.dz").json()
        self.assertEqual(d["payment_status"], "PENDING")
        self.assertEqual(Payment.objects.count(), 0)
