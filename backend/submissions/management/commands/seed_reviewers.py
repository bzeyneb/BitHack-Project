
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.conf import settings

from accounts.models import Institution, UserProfile
from events.models import Event, CommitteeMember


User = get_user_model()


class Command(BaseCommand):

    help = "Create M3 demonstration scientific committee"

    @transaction.atomic
    def handle(self, *args, **options):

        if not settings.DEBUG:
            raise CommandError(
                "This command is reserved for local development."
            )

        event = Event.objects.get(
            slug="m3-demo-icai-2026"
        )

        reviewers = [
            {
                "username": "m3_reviewer1",
                "first_name": "Reviewer",
                "last_name": "One",
                "institution": "Université Badji Mokhtar Annaba",
                "country": "Algérie",
                "expertise": "Cybersecurity, Network Security, IDS",
            },
            {
                "username": "m3_reviewer2",
                "first_name": "Reviewer",
                "last_name": "Two",
                "institution": "Université de Nouakchott",
                "country": "Mauritanie",
                "expertise": "Deep Learning, Artificial Intelligence",
            },
            {
                "username": "m3_reviewer3",
                "first_name": "Reviewer",
                "last_name": "Three",
                "institution": "USTHB",
                "country": "Algérie",
                "expertise": (
                    "Intrusion Detection, Cybersecurity, "
                    "Network Security, Deep Learning, IDS"
                ),
            },
            {
                "username": "m3_reviewer4",
                "first_name": "Reviewer",
                "last_name": "Four",
                "institution": "Université de Constantine",
                "country": "Algérie",
                "expertise": (
                    "Machine Learning, Deep Learning, "
                    "Artificial Intelligence, Data Science"
                ),
            },
            {
                "username": "m3_reviewer5",
                "first_name": "Reviewer",
                "last_name": "Five",
                "institution": "Université de Tlemcen",
                "country": "Algérie",
                "expertise": (
                    "Cloud Computing, IoT, "
                    "Distributed Systems"
                ),
            },
        ]

        for item in reviewers:

            institution, _ = Institution.objects.get_or_create(
                name=item["institution"],
                defaults={
                    "type": Institution.InstitutionType.EXTERNAL,
                    "country": item["country"],
                }
            )

            user, created = User.objects.get_or_create(
                username=item["username"],
                defaults={
                    "first_name": item["first_name"],
                    "last_name": item["last_name"],
                    "email": f'{item["username"]}@example.com',
                }
            )

            if created:
                user.set_unusable_password()
                user.save()

            UserProfile.objects.update_or_create(
                user=user,
                defaults={
                    "institution": institution,
                    "is_external": True,
                }
            )

            member, _ = CommitteeMember.objects.update_or_create(
                event=event,
                user=user,
                defaults={
                    "role": CommitteeMember.Role.REVIEWER,
                    "affiliation": institution,
                    "expertise": item["expertise"],
                    "invitation_status": (
                        CommitteeMember.InvitationStatus.ACCEPTED
                    ),
                    "accepted_at": timezone.now(),
                }
            )

            self.stdout.write(
                f"Reviewer {member.id}: "
                f"{user.username} | "
                f"{institution.name}"
            )

        # Create committee president

        president, created = User.objects.get_or_create(
            username="m3_president",
            defaults={
                "first_name": "Committee",
                "last_name": "President",
                "email": "president@example.com",
            }
        )

        if created:
            president.set_unusable_password()
            president.save()

        UserProfile.objects.update_or_create(
            user=president,
            defaults={
                "institution": event.institution,
                "is_external": False,
            }
        )

        CommitteeMember.objects.update_or_create(
            event=event,
            user=president,
            defaults={
                "role": CommitteeMember.Role.PRESIDENT,
                "affiliation": event.institution,
                "expertise": "Scientific Research, Computer Science",
                "invitation_status": (
                    CommitteeMember.InvitationStatus.ACCEPTED
                ),
                "accepted_at": timezone.now(),
            }
        )

        self.stdout.write(
            self.style.SUCCESS(
                "\nScientific committee created successfully!"
            )
        )

        self.stdout.write(
            f"Total committee members: "
            f"{event.committee_members.count()}"
        )
