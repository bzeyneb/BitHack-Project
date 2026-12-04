from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from documents.models import Attendance
from events.models import Event
from registrations.models import Payment, Registration, RegistrationCategory

from payments_api.models import (
    CategoryOnlinePrice,
    EventConfig,
    Lodging,
    LodgingBooking,
    OrganizationMember,
    RegistrationInfo,
)

PRENOMS = [
    "Amina", "Yacine", "Lina", "Karim", "Sara", "Mehdi", "Nadia", "Rayan",
    "Meriem", "Anis", "Imane", "Walid", "Khadija", "Sofiane", "Asma",
]
NOMS = [
    "Benali", "Bouzid", "Hamidi", "Cherif", "Messaoudi", "Taleb", "Brahimi",
    "Slimani", "Haddad", "Ferhat", "Larbi", "Mansouri", "Kaci", "Rahmani", "Saadi",
]
TARIFS = {
    RegistrationCategory.CategoryType.PRESENTER: 5000,
    RegistrationCategory.CategoryType.AUDITOR: 3000,
    RegistrationCategory.CategoryType.STUDENT: 1000,
}
COMITE = [
    ("Sofiane Mansouri", OrganizationMember.Role.TREASURER),
    ("Imane Brahimi", OrganizationMember.Role.LOGISTICS),
    ("Walid Kaci", OrganizationMember.Role.VOLUNTEER),
    ("Asma Rahmani", OrganizationMember.Role.VOLUNTEER),
]
NOMBRE = 30
CAPACITE_DEMO = 40


class Command(BaseCommand):
    help = (
        "Cree 30 inscrits de demonstration (3 categories, presentiel et en ligne), "
        "un tarif en ligne, une capacite, un comite d'organisation et des hebergements. "
        "Repetable sans doublon."
    )

    def add_arguments(self, parser):
        parser.add_argument("--event", type=int,
                            help="id de l'evenement (defaut : le premier)")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["event"]:
            evenement = Event.objects.filter(pk=options["event"]).first()
        else:
            evenement = Event.objects.order_by("id").first()
        if evenement is None:
            raise CommandError("Aucun evenement : creez-en un d'abord.")

        categories = []
        for nom, prix in TARIFS.items():
            categorie, _ = RegistrationCategory.objects.get_or_create(
                event=evenement, name=nom, defaults={"price": prix}
            )
            # tarif en ligne : moitie prix, pour montrer la difference (RG-09)
            CategoryOnlinePrice.objects.get_or_create(
                category=categorie, defaults={
                    "price": Decimal(categorie.price) / 2}
            )
            categories.append(categorie)

        # capacite en presentiel (RG-10) et comite d'organisation (RG-11)
        EventConfig.objects.get_or_create(
            event=evenement, defaults={"capacity_onsite": CAPACITE_DEMO}
        )
        for nom, role in COMITE:
            OrganizationMember.objects.get_or_create(
                event=evenement, full_name=nom, defaults={"role": role}
            )

        # hebergement en residence universitaire (IN-06)
        residence_a, _ = Lodging.objects.get_or_create(
            event=evenement, name="Résidence universitaire A",
            defaults={
                "description": "Chambres doubles, petit-déjeuner inclus", "places": 12},
        )
        residence_b, _ = Lodging.objects.get_or_create(
            event=evenement, name="Résidence universitaire B",
            defaults={"description": "Chambres individuelles", "places": 6},
        )

        User = get_user_model()
        pointeur = User.objects.filter(groups__name="A3").first()
        systeme, cree = User.objects.get_or_create(
            username="pointage-en-ligne", defaults={"is_active": True}
        )
        if cree:
            systeme.set_unusable_password()
            systeme.save()

        def reserver(reg, reste):
            """Quelques reservations d'hebergement, dans la limite du quota."""
            residence = residence_a if reste == 1 else residence_b
            if residence.bookings.count() < residence.places:
                LodgingBooking.objects.get_or_create(
                    registration=reg, defaults={"lodging": residence}
                )

        maintenant = timezone.now()
        crees = 0
        pointes = 0
        en_ligne = 0

        for i in range(NOMBRE):
            email = f"participant{i + 1:02d}@demo.example"
            existante = Registration.objects.filter(
                event=evenement, email=email
            ).first()
            if existante is not None:
                # inscriptions creees par une ancienne version : on complete le consentement
                info, _ = RegistrationInfo.objects.get_or_create(
                    registration=existante,
                    defaults={"consent_at": maintenant,
                              "mode": RegistrationInfo.Mode.ONSITE},
                )
                if (
                    existante.payment_status == Registration.PaymentStatus.PAID
                    and info.mode == RegistrationInfo.Mode.ONSITE
                    and i % 10 in (1, 4)
                ):
                    reserver(existante, i % 10)
                continue

            categorie = categories[i % 3]
            mode = (
                RegistrationInfo.Mode.ONLINE if i % 4 == 3
                else RegistrationInfo.Mode.ONSITE
            )
            prix = categorie.price
            if mode == RegistrationInfo.Mode.ONLINE:
                prix = CategoryOnlinePrice.objects.get(
                    category=categorie).price

            reg = Registration.objects.create(
                event=evenement,
                # 30 noms differents : le nom change a chaque tour de prenoms
                full_name=(
                    f"{PRENOMS[i % len(PRENOMS)]} "
                    f"{NOMS[(i * 7 + i // len(PRENOMS)) % len(NOMS)]}"
                ),
                email=email,
                category=categorie,
                amount=prix,
            )
            RegistrationInfo.objects.create(
                registration=reg, mode=mode, consent_at=maintenant
            )
            crees += 1
            if mode == RegistrationInfo.Mode.ONLINE:
                en_ligne += 1

            # payes, en attente, ou premier paiement echoue (reessai possible)
            reste = i % 10
            if reste <= 6:
                Payment.objects.create(
                    registration=reg,
                    amount=reg.amount,
                    status=Payment.Status.SUCCESS,
                    confirmed_at=maintenant - timedelta(hours=i),
                )
                reg.payment_status = Registration.PaymentStatus.PAID
                reg.save()
                if mode == RegistrationInfo.Mode.ONSITE and reste in (1, 4):
                    reserver(reg, reste)
                if reste <= 2:
                    # en ligne : la connexion vaut pointage ; sur place : l'agent ATS
                    auteur = systeme if mode == RegistrationInfo.Mode.ONLINE else pointeur
                    if auteur:
                        Attendance.objects.create(
                            registration=reg, checked_by=auteur)
                        pointes += 1
            elif reste == 9:
                Payment.objects.create(
                    registration=reg,
                    amount=reg.amount,
                    status=Payment.Status.FAILED,
                    failure_reason="Paiement refuse (simulation)",
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"{crees} inscrit(s) cree(s) pour '{evenement}' "
                f"(dont {en_ligne} en ligne), {pointes} pointe(s)."
            )
        )
