import json
from django.core.cache import cache
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from rest_framework.test import APITestCase

from accounts.models import Institution
from events.models import Event, Theme
from core.models import Notification, AuditLog

from .models import Submission, SubmissionAuthor
from .test_anonymity_guard import make_pdf


User = get_user_model()


class SmartAnonymityAPITests(APITestCase):

    def setUp(self):

        # Isolated temporary PDF storage
        self.temp_media = TemporaryDirectory()
        self.addCleanup(self.temp_media.cleanup)

        self.storage_settings = override_settings(
            MEDIA_ROOT=self.temp_media.name,
            STORAGES={
                "default": {
                    "BACKEND": (
                        "django.core.files.storage."
                        "FileSystemStorage"
                    ),
                    "OPTIONS": {
                        "location": self.temp_media.name
                    }
                },
                "staticfiles": {
                    "BACKEND": (
                        "django.contrib.staticfiles.storage."
                        "StaticFilesStorage"
                    )
                }
            }
        )

        self.storage_settings.enable()
        self.addCleanup(self.storage_settings.disable)

        # Create test institution
        self.institution = Institution.objects.create(
            name="Universite Test Scientifique",
            type=Institution.InstitutionType.UNIVERSITY
        )

        # Create test users
        self.organizer = User.objects.create_user(
            username="test_organizer"
        )

        self.author = User.objects.create_user(
            username="test_author",
            email="alice@example.com"
        )

        # Authenticate the author
        self.client.force_authenticate(
            user=self.author
        )

        now = timezone.now()

        # Create an open scientific event
        self.event = Event.objects.create(
            title="Scientific Conference Test",
            slug="scientific-conference-test",
            event_type=Event.EventType.CONFERENCE,
            organizer=self.organizer,
            institution=self.institution,
            status=Event.Status.PUBLISHED,
            submission_start=now - timedelta(days=1),
            submission_deadline=now + timedelta(days=2),
            review_deadline=now + timedelta(days=5),
            notification_date=now + timedelta(days=7),
            reviewers_per_paper=2
        )

        self.theme = Theme.objects.create(
            event=self.event,
            name="Artificial Intelligence"
        )

        self.url = "/api/submissions/"

    def make_payload(
        self,
        anonymous_text,
        identical=False
    ):

        original = make_pdf(
            "Alice Demo - alice@example.com",
            "original.pdf"
        )

        if identical:

            anonymous = SimpleUploadedFile(
                "anonymous.pdf",
                original.read(),
                content_type="application/pdf"
            )

            original.seek(0)

        else:

            anonymous = make_pdf(
                anonymous_text,
                "anonymous.pdf"
            )

        return {
            "event": self.event.id,
            "theme": self.theme.id,
            "title": "Deep Learning for Cybersecurity",
            "abstract": (
                "This research studies intrusion detection "
                "using deep learning techniques."
            ),
            "keywords": "AI, Deep Learning, Cybersecurity",
            "original_file": original,
            "anonymous_file": anonymous,
            "authors": json.dumps([
                {
                    "full_name": "Alice Demo",
                    "email": "alice@example.com",
                    "institution": self.institution.id,
                    "author_order": 1
                }
            ])
        }

    def submit(
        self,
        anonymous_text,
        identical=False
    ):

        return self.client.post(
            self.url,
            self.make_payload(
                anonymous_text,
                identical=identical
            ),
            format="multipart"
        )

    def assert_no_submission_created(self):

        self.assertEqual(
            Submission.objects.count(), 0
        )

        self.assertEqual(
            SubmissionAuthor.objects.count(), 0
        )

        self.assertEqual(
            Notification.objects.count(), 0
        )

        self.assertEqual(
            AuditLog.objects.count(), 0
        )

        stored_files = [
            path
            for path in Path(
                self.temp_media.name
            ).rglob("*")
            if path.is_file()
        ]

        self.assertEqual(stored_files, [])

    # T01 - Accept a valid anonymous article

    def test_accept_clean_anonymous_pdf(self):

        response = self.submit(
            "Deep learning for intrusion detection"
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data
        )

        self.assertEqual(
            Submission.objects.count(), 1
        )

        submission = Submission.objects.get()

        self.assertEqual(
            submission.submitted_by,
            self.author
        )

        self.assertEqual(
            submission.authors.count(), 1
        )

        self.assertTrue(
            submission.original_file.storage.exists(
                submission.original_file.name
            )
        )

        self.assertTrue(
            submission.anonymous_file.storage.exists(
                submission.anonymous_file.name
            )
        )

        # V2: notify both author and organizer
        self.assertEqual(
            Notification.objects.count(), 2
        )

        self.assertEqual(
            Notification.objects.filter(
                user=self.author,
                event=self.event,
                type=Notification.NotificationType.SUBMISSION
            ).count(),
            1
        )

        self.assertEqual(
            Notification.objects.filter(
                user=self.organizer,
                event=self.event,
                type=Notification.NotificationType.SUBMISSION
            ).count(),
            1
        )

        self.assertEqual(
            AuditLog.objects.count(), 1
        )

    # T02 - Reject identical documents

    def test_reject_identical_pdfs(self):

        response = self.submit(
            "",
            identical=True
        )

        self.assertEqual(
            response.status_code,
            400,
            response.data
        )

        self.assertIn(
            "anonymous_file",
            response.data
        )

        self.assertIn(
            "identiques",
            str(response.data)
        )

        self.assert_no_submission_created()

    # T03 - Reject visible author name

    def test_reject_author_name(self):

        response = self.submit(
            "Research conducted by Alice Demo"
        )

        self.assertEqual(
            response.status_code,
            400,
            response.data
        )

        self.assertIn(
            "anonymous_file",
            response.data
        )

        self.assertIn(
            "nom de l'auteur",
            str(response.data)
        )

        self.assert_no_submission_created()

    # T04 - Reject visible email

    def test_reject_author_email(self):

        response = self.submit(
            "Contact: alice@example.com"
        )

        self.assertEqual(
            response.status_code,
            400,
            response.data
        )

        self.assertIn(
            "anonymous_file",
            response.data
        )

        self.assertIn(
            "e-mail",
            str(response.data)
        )

        self.assert_no_submission_created()

    # T05 - Allow medium-risk affiliation

    def test_allow_affiliation_mention(self):

        response = self.submit(
            "Dataset from Universite Test Scientifique"
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data
        )

        self.assertEqual(
            Submission.objects.count(), 1
        )

    # T06 - Reject PDF without readable text

    def test_reject_pdf_without_text(self):

        response = self.submit("")

        self.assertEqual(
            response.status_code,
            400,
            response.data
        )

        self.assertIn(
            "anonymous_file",
            response.data
        )

        self.assert_no_submission_created()

    # T07 - Reject unauthenticated submission

    def test_reject_unauthenticated_user(self):

        self.client.force_authenticate(user=None)

        response = self.submit(
            "Anonymous scientific research"
        )

        self.assertIn(
            response.status_code,
            [401, 403]
        )

        self.assert_no_submission_created()

    # T08 - Reject submission after deadline

    def test_reject_closed_submission(self):

        now = timezone.now()

        self.event.submission_start = (
            now - timedelta(days=3)
        )

        self.event.submission_deadline = (
            now - timedelta(days=1)
        )

        self.event.save(
            update_fields=[
                "submission_start",
                "submission_deadline"
            ]
        )

        response = self.submit(
            "Anonymous scientific research"
        )

        self.assertEqual(
            response.status_code,
            400,
            response.data
        )

        self.assert_no_submission_created()


      # ==========================================
    # PRELIMINARY ANONYMITY CHECK TESTS
    # ==========================================

    def check_anonymity(self, anonymous_text, identical=False):

        return self.client.post(
            "/api/submissions/check-anonymity/",
            self.make_payload(
                anonymous_text,
                identical=identical
            ),
            format="multipart"
        )

    # T09 - Preliminary LOW risk

    def test_precheck_low_risk(self):

        cache.clear()

        response = self.check_anonymity(
            "Deep learning for intrusion detection"
        )

        self.assertEqual(
            response.status_code, 200, response.data
        )

        self.assertTrue(
            response.data["analysis_completed"]
        )

        self.assertTrue(
            response.data["can_submit"]
        )

        self.assertEqual(
            response.data["anonymity_report"]["risk_level"],
            "LOW"
        )

        self.assert_no_submission_created()

    # T10 - Preliminary HIGH risk

    def test_precheck_high_risk(self):

        cache.clear()

        response = self.check_anonymity(
            "Research by Alice Demo"
        )

        self.assertEqual(
            response.status_code, 200, response.data
        )

        self.assertFalse(
            response.data["can_submit"]
        )

        self.assertEqual(
            response.data["anonymity_report"]["risk_level"],
            "HIGH"
        )

        self.assert_no_submission_created()

    # T11 - Preliminary MEDIUM risk

    def test_precheck_medium_risk(self):

        cache.clear()

        response = self.check_anonymity(
            "Dataset from Universite Test Scientifique"
        )

        self.assertEqual(
            response.status_code, 200, response.data
        )

        self.assertTrue(
            response.data["can_submit"]
        )

        self.assertEqual(
            response.data["anonymity_report"]["risk_level"],
            "MEDIUM"
        )

        self.assert_no_submission_created()

    # T12 - Detect identical files

    def test_precheck_identical_files(self):

        cache.clear()

        response = self.check_anonymity(
            "",
            identical=True
        )

        self.assertEqual(
            response.status_code, 200, response.data
        )

        report = response.data["anonymity_report"]

        self.assertTrue(report["identical_files"])

        self.assertFalse(response.data["can_submit"])

        self.assertEqual(report["risk_level"], "HIGH")

        self.assert_no_submission_created()

    # T13 - Authentication required

    def test_precheck_requires_authentication(self):

        cache.clear()

        self.client.force_authenticate(user=None)

        response = self.check_anonymity(
            "Anonymous scientific research"
        )

        self.assertIn(
            response.status_code, [401, 403]
        )

        self.assert_no_submission_created()

    # T14 - Prevent bypass of final validation

    def test_precheck_cannot_bypass_final_validation(self):

        cache.clear()

        preliminary = self.check_anonymity(
            "Anonymous scientific research"
        )

        self.assertEqual(
            preliminary.status_code, 200
        )

        self.assertTrue(
            preliminary.data["can_submit"]
        )

        # Replace the PDF after preliminary approval
        final_response = self.submit(
            "Research by Alice Demo"
        )

        self.assertEqual(
            final_response.status_code, 400
        )

        self.assert_no_submission_created()

    # T15 - Rate limiting

    def test_precheck_rate_limiting(self):

        cache.clear()

        for index in range(10):

            response = self.check_anonymity(
                f"Anonymous scientific research {index}"
            )

            self.assertEqual(
                response.status_code, 200, response.data
            )

        response = self.check_anonymity(
            "Additional analysis request"
        )

        self.assertEqual(
            response.status_code, 429, response.data
        )

        self.assert_no_submission_created()

        cache.clear()

    # T16 - Confidential response

    def test_precheck_no_cache(self):

        cache.clear()

        response = self.check_anonymity(
            "Anonymous scientific research"
        )

        self.assertEqual(
            response.status_code, 200
        )

        self.assertIn(
            "no-store",
            response["Cache-Control"]
        )

        self.assert_no_submission_created()