"""Deplace les dates de la conference de demonstration pour la demo.

    python manage.py demo_phase appel        # appel ouvert (etape 2)
    python manage.py demo_phase evaluation   # appel clos (etapes 3 et 4)
    python manage.py demo_phase date-limite  # J-15 depasse (etape 6)
    python manage.py demo_phase termine      # evenement fini (etape 8)

Seules les dates changent ; les regles metier restent appliquees par le code.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from events.models import Event
from programs.models import ProgramSettings
from submissions.models import ReviewAssignment

from .seed_demo import CONFERENCE_SLUG

# phase -> (ouverture, cloture, fin evaluation, notification, debut evenement)
# en jours par rapport a maintenant
PHASES = {
    "appel": (-10, 10, 30, 40, 120),
    "evaluation": (-20, -1, 15, 20, 120),
    "date-limite": (-60, -40, -25, -20, 14),
    "pendant": (-90, -70, -55, -50, -1),
    "termine": (-90, -70, -55, -50, -3),
}


class Command(BaseCommand):
    help = "Place la conference de demonstration dans une phase donnee."

    def add_arguments(self, parser):
        parser.add_argument("phase", choices=PHASES)

    @transaction.atomic
    def handle(self, *args, **options):
        event = Event.objects.filter(slug=CONFERENCE_SLUG).first()
        if event is None:
            raise CommandError("Lancez d'abord : python manage.py seed_demo")

        now = timezone.now()
        opening, closing, review, notice, start = (
            now + timedelta(days=days) for days in PHASES[options["phase"]]
        )

        # Decalage en jours entiers pour garder les horaires des sessions.
        shift = timedelta(days=(start.date() - event.start_date.date()).days)
        event.submission_start = opening
        event.submission_deadline = closing
        event.review_deadline = review
        event.notification_date = notice
        event.start_date += shift
        event.end_date += shift
        event.save()

        for session in event.scientific_sessions.all():
            session.start_at += shift
            session.end_at += shift
            session.save(update_fields=["start_at", "end_at", "updated_at"])

        self.set_author_deadline(event, options["phase"])

        if review > now:
            ReviewAssignment.objects.filter(
                submission__event=event,
                status__in=["ASSIGNED", "IN_PROGRESS"],
            ).update(deadline=min(review, now + timedelta(days=15)))

        self.stdout.write(
            self.style.SUCCESS(f"Conference en phase « {options['phase']} ».")
        )

    def set_author_deadline(self, event, phase):
        """Date limite RG-08.

        Apres un deplacement de dates, le J-15 calcule tomberait avant la
        creation des inscriptions de demonstration. La limite est donc posee
        a l'instant present : les paiements deja faits restent valables.
        """
        program, _ = ProgramSettings.objects.get_or_create(event=event)
        if phase in ("appel", "evaluation"):
            program.author_registration_deadline = None
        elif program.author_registration_deadline is None:
            program.author_registration_deadline = timezone.now()
        program.save(
            update_fields=["author_registration_deadline", "updated_at"]
        )
