import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError

from accounts.models import UserProfile
from events.models import Event
from payments_api.models import EventATS


class Command(BaseCommand):
    help = "Cree (ou met a jour) le compte ATS et l'affecte a tous les evenements."

    def handle(self, *args, **options):
        username = os.environ.get("ATS_USERNAME", "ats")
        password = os.environ.get("ATS_PASSWORD")
        if not password:
            raise CommandError(
                "Variable d'environnement ATS_PASSWORD manquante.")
        if len(password) < 10:
            raise CommandError(
                "ATS_PASSWORD doit faire au moins 10 caracteres.")

        User = get_user_model()
        user, cree = User.objects.get_or_create(username=username)
        user.set_password(password)
        user.is_active = True
        user.save()

        groupe, _ = Group.objects.get_or_create(name="A3")
        user.groups.add(groupe)

        # Le pointage exige un profil rattache a l'entite de l'evenement.
        profil, _ = UserProfile.objects.get_or_create(user=user)
        premier = Event.objects.order_by("id").first()
        if profil.institution_id is None and premier:
            profil.institution = premier.institution
            profil.save(update_fields=["institution", "updated_at"])

        affectations = 0
        for evenement in Event.objects.all():
            _, nouvelle = EventATS.objects.get_or_create(
                event=evenement, user=user)
            affectations += int(nouvelle)

        etat = "cree" if cree else "mis a jour"
        self.stdout.write(
            self.style.SUCCESS(
                f"Compte ATS '{username}' {etat}, {affectations} nouvelle(s) affectation(s)."
            )
        )
