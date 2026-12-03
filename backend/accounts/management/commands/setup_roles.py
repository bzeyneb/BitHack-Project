
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group
from django.db import transaction


class Command(BaseCommand):

    help = "Initialise les roles RBAC de la plateforme"

    @transaction.atomic
    def handle(self, *args, **options):

        roles = {
            "A1": "Etudiant",
            "A2": "Enseignant",
            "A3": "Personnel ATS",
            "N1": "Departement",
            "N2": "Faculte",
            "N3": "Rectorat",
            "N4": "Directeur de laboratoire",
        }

        for code, description in roles.items():

            group, created = Group.objects.get_or_create(
                name=code
            )

            if created:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"[CREATED] {code} - {description}"
                    )
                )
            else:
                self.stdout.write(
                    f"[EXISTS] {code} - {description}"
                )

        self.stdout.write(
            self.style.SUCCESS(
                "\nRBAC roles initialized successfully."
            )
        )
