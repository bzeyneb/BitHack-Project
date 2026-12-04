from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from documents.models import Attendance
from events.models import Event
from registrations.models import Payment, Registration, RegistrationCategory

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
NOMBRE = 30


class Command(BaseCommand):
    help = "Cree 30 inscrits de demonstration (3 categories). Repetable sans doublon."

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
            categories.append(categorie)

        pointeur = get_user_model().objects.filter(groups__name="ATS").first()
        maintenant = timezone.now()
        crees = 0
        pointes = 0

        for i in range(NOMBRE):
            email = f"participant{i + 1:02d}@demo.example"
            if Registration.objects.filter(event=evenement, email=email).exists():
                continue

            categorie = categories[i % 3]
            reg = Registration.objects.create(
                event=evenement,
                full_name=f"{PRENOMS[i % len(PRENOMS)]} {NOMS[(i * 7) % len(NOMS)]}",
                email=email,
                category=categorie,
                amount=categorie.price,
            )
            crees += 1

            # 21 payes, 6 en attente, 3 avec un premier paiement echoue (reessai possible)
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
                if pointeur and reste <= 2:
                    Attendance.objects.create(
                        registration=reg, checked_by=pointeur)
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
                f"{crees} inscrit(s) cree(s) pour '{evenement}', dont {pointes} pointe(s)."
            )
        )
