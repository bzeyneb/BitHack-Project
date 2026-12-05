import io
import tempfile

from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from events.models import CommitteeMember, Event
from programs.models import ScientificGuest
from programs.withdrawal_service import process_event_registration_deadline
from registrations.models import Registration
from submissions.models import Submission, SubmissionAuthor
from submissions.services import (
    assign_reviewers,
    declare_review_conflict,
    decide_submission,
)

from .management.commands.seed_demo import (
    ACCOUNTS,
    CONFERENCE_SLUG,
    LOCAL_DEMO_PASSWORD,
)


User = get_user_model()


def run(*args):
    call_command(*args, stdout=io.StringIO())


@override_settings(
    DEBUG=True,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class SeedDemoTests(TestCase):

    def conference(self):
        return Event.objects.get(slug=CONFERENCE_SLUG)

    def test_kit_volumes_and_replay(self):
        run("seed_demo")
        run("seed_demo")
        conference = self.conference()
        self.assertEqual(Event.objects.count(), 4)
        self.assertEqual(
            set(Event.objects.values_list("status", flat=True)), {"DRAFT"}
        )
        self.assertEqual(conference.themes.count(), 4)
        self.assertEqual(conference.committee_members.count(), 6)
        self.assertEqual(
            conference.committee_members.filter(
                user__profile__is_external=True
            ).count(),
            2,
        )
        self.assertEqual(conference.submissions.count(), 12)
        self.assertEqual(
            SubmissionAuthor.objects.values("institution").distinct().count(), 3
        )
        self.assertEqual(ScientificGuest.objects.count(), 2)
        self.assertEqual(
            Registration.objects.exclude(
                category__name__in=["GUEST", "VOLUNTEER"]
            ).count(), 30
        )

    def test_external_author_only_sees_own_papers(self):
        run("seed_demo")
        mine = Submission.objects.filter(submitted_by__username="auteur.externe")
        self.assertEqual(mine.count(), 3)
        for item in mine:
            self.assertEqual(
                item.authors.first().email, "auteur.externe@example.com"
            )

    def test_rerun_repairs_an_older_database(self):
        run("seed_demo")
        owner = User.objects.get(username="auteur.externe")
        Submission.objects.update(submitted_by=owner)
        run("seed_demo")
        self.assertEqual(
            Submission.objects.filter(submitted_by=owner).count(), 3
        )
        self.assertEqual(
            Registration.objects.exclude(
                category__name__in=["GUEST", "VOLUNTEER"]
            ).count(), 30
        )

    def test_every_account_can_log_in(self):
        run("seed_demo")
        for username in ACCOUNTS:
            self.assertIsNotNone(
                authenticate(username=username, password=LOCAL_DEMO_PASSWORD),
                username,
            )

    def test_steps_two_to_four_and_six(self):
        run("seed_demo", "--publier-conference")
        conference = self.conference()
        self.assertEqual(
            SubmissionAuthor.objects.filter(
                email="auteur.externe@example.com", author_order=1
            ).count(),
            3,
        )

        run("demo_phase", "evaluation")
        president = CommitteeMember.objects.get(
            event=conference, role="PRESIDENT"
        ).user
        target = conference.submissions.get(
            title__startswith="Apprentissage profond"
        )
        assigned = assign_reviewers(submission_id=target.pk, actor=president)
        self.assertEqual(len(assigned), 2)
        first = assigned[0]
        result = declare_review_conflict(
            assignment_id=first.pk,
            actor=first.reviewer.user,
            reason="Collaboration récente.",
        )
        self.assertTrue(result["replacement_success"])

        divergent = conference.submissions.get(
            title__startswith="Détection d'intrusions"
        )
        decide_submission(
            submission_id=divergent.pk,
            actor=president,
            decision="ACCEPTED",
            accepted_format="ORAL",
        )

        run("demo_phase", "date-limite")
        process_event_registration_deadline(conference.pk)
        withdrawn = Submission.objects.filter(is_withdrawn=True)
        self.assertEqual(
            [item.title[:7] for item in withdrawn], ["Capteur"]
        )
        self.assertGreater(self.conference().start_date, timezone.now())
