import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from rest_framework.test import APITestCase

from accounts.models import Institution
from events.models import Event, Theme, CommitteeMember
from core.models import AuditLog

from .models import Submission, SubmissionAuthor, ReviewAssignment
from .services import assign_reviewers


User = get_user_model()


class MatchingAPITests(APITestCase):

    def setUp(self):

        # ==========================================
        # 1. INSTITUTIONS
        # ==========================================

        self.author_institution = Institution.objects.create(
            name="University Author Test",
            type=Institution.InstitutionType.UNIVERSITY
        )

        self.reviewer_institution = Institution.objects.create(
            name="University Reviewer Test",
            type=Institution.InstitutionType.UNIVERSITY
        )

        # ==========================================
        # 2. USERS
        # ==========================================

        self.author = User.objects.create_user(
            username="matching_author",
            email="author@example.com"
        )

        self.president = User.objects.create_user(
            username="matching_president"
        )

        self.reviewer = User.objects.create_user(
            username="matching_reviewer"
        )

        self.other_president = User.objects.create_user(
            username="other_event_president"
        )

        # ==========================================
        # 3. SCIENTIFIC EVENTS
        # ==========================================

        now = timezone.now()

        self.event = Event.objects.create(
            title="Matching Scientific Conference",
            slug="matching-scientific-conference",
            event_type=Event.EventType.CONFERENCE,
            organizer=self.president,
            institution=self.author_institution,
            status=Event.Status.PUBLISHED,
            submission_start=now - timedelta(days=3),
            submission_deadline=now - timedelta(days=1),
            review_deadline=now + timedelta(days=3),
            notification_date=now + timedelta(days=5),
            reviewers_per_paper=1
        )

        self.other_event = Event.objects.create(
            title="Other Scientific Conference",
            slug="other-scientific-conference",
            event_type=Event.EventType.CONFERENCE,
            organizer=self.other_president,
            institution=self.reviewer_institution,
            status=Event.Status.PUBLISHED
        )

        self.theme = Theme.objects.create(
            event=self.event,
            name="Artificial Intelligence"
        )

        # ==========================================
        # 4. SCIENTIFIC COMMITTEE
        # ==========================================

        CommitteeMember.objects.create(
            event=self.event,
            user=self.president,
            affiliation=self.author_institution,
            role=CommitteeMember.Role.PRESIDENT,
            invitation_status=(
                CommitteeMember.InvitationStatus.ACCEPTED
            )
        )

        self.reviewer_member = CommitteeMember.objects.create(
            event=self.event,
            user=self.reviewer,
            affiliation=self.reviewer_institution,
            role=CommitteeMember.Role.REVIEWER,
            expertise=(
                "Artificial Intelligence, Deep Learning, "
                "Intrusion Detection, Cybersecurity"
            ),
            invitation_status=(
                CommitteeMember.InvitationStatus.ACCEPTED
            )
        )

        CommitteeMember.objects.create(
            event=self.other_event,
            user=self.other_president,
            affiliation=self.reviewer_institution,
            role=CommitteeMember.Role.PRESIDENT,
            invitation_status=(
                CommitteeMember.InvitationStatus.ACCEPTED
            )
        )

        # ==========================================
        # 5. SUBMISSION
        # ==========================================

        self.submission = Submission.objects.create(
            event=self.event,
            theme=self.theme,
            submitted_by=self.author,
            title="Deep Learning for Intrusion Detection",
            abstract=(
                "Artificial intelligence and deep learning "
                "for cybersecurity and intrusion detection."
            ),
            keywords=(
                "Artificial Intelligence, Deep Learning, "
                "Cybersecurity"
            ),
            original_file="tests/original.pdf",
            anonymous_file="tests/anonymous.pdf",
            status=Submission.Status.SUBMITTED
        )

        SubmissionAuthor.objects.create(
            submission=self.submission,
            full_name="Matching Test Author",
            email=self.author.email,
            institution=self.author_institution,
            author_order=1
        )

        # ==========================================
        # 6. REAL MATCHING SERVICE
        # ==========================================

        assign_reviewers(
             submission_id=self.submission.id,
               actor=self.president
)

        self.assignment = ReviewAssignment.objects.get(
            submission=self.submission
        )

        self.audit = AuditLog.objects.get(
            action=AuditLog.Action.ASSIGN,
            target_type="ReviewAssignment",
            target_id=str(self.assignment.id)
        )

        self.committee_url = (
            f"/api/committee/submissions/"
            f"{self.submission.id}/"
        )

        self.author_url = (
            f"/api/submissions/{self.submission.id}/"
        )

        self.reviewer_url = (
            f"/api/reviewer/assignments/"
            f"{self.assignment.id}/"
        )

        self.forbidden_fields = [
            "matching_explanation",
            "scientific_similarity",
            "workload_at_assignment",
            "workload_score",
            "final_score",
            "fallback_used"
        ]

    def get_president_response(self):

        self.client.force_authenticate(
            user=self.president
        )

        return self.client.get(self.committee_url)

    def assert_no_matching_leak(self, response):

        self.assertEqual(
            response.status_code, 200, response.data
        )

        payload = json.dumps(
            response.data,
            default=str
        )

        for field in self.forbidden_fields:
            self.assertNotIn(
                f'"{field}"',
                payload
            )

    # T01 - Authorized president

    def test_president_can_access_explanation(self):

        response = self.get_president_response()

        self.assertEqual(
            response.status_code, 200, response.data
        )

        self.assertEqual(
            len(response.data["assignments"]), 1
        )

        explanation = response.data[
            "assignments"
        ][0]["matching_explanation"]

        self.assertIsNotNone(explanation)
        self.assertTrue(explanation["historical"])

    # T02 - Scores match the historical AuditLog

    def test_scores_match_audit_log(self):

        response = self.get_president_response()

        self.assertEqual(response.status_code, 200)

        explanation = response.data[
            "assignments"
        ][0]["matching_explanation"]

        self.assertEqual(
            explanation["scientific_similarity"],
            float(self.audit.details["similarity"])
        )

        self.assertEqual(
            explanation["final_score"],
            float(self.audit.details["final_score"])
        )

        self.assertEqual(
            explanation["workload_at_assignment"],
            self.audit.details["workload"]
        )

    # T03 - Author cannot access committee API

    def test_author_cannot_access_explanation(self):

        self.client.force_authenticate(
            user=self.author
        )

        response = self.client.get(self.committee_url)

        self.assertIn(
            response.status_code, [403, 404]
        )

    # T04 - Reviewer cannot access committee API

    def test_reviewer_cannot_access_explanation(self):

        self.client.force_authenticate(
            user=self.reviewer
        )

        response = self.client.get(self.committee_url)

        self.assertIn(
            response.status_code, [403, 404]
        )

    # T05 - Anonymous user cannot access committee API

    def test_anonymous_cannot_access_explanation(self):

        self.client.force_authenticate(user=None)

        response = self.client.get(self.committee_url)

        self.assertIn(
            response.status_code, [401, 403]
        )

    # T06 - Cross-event isolation

    def test_other_event_president_is_denied(self):

        self.client.force_authenticate(
            user=self.other_president
        )

        response = self.client.get(self.committee_url)

        self.assertIn(
            response.status_code, [403, 404]
        )

    # T07 - No matching information in author API

    def test_author_api_does_not_leak_matching(self):

        self.client.force_authenticate(
            user=self.author
        )

        response = self.client.get(self.author_url)

        self.assert_no_matching_leak(response)

    # T08 - No matching information in reviewer API

    def test_reviewer_api_does_not_leak_matching(self):

        self.client.force_authenticate(
            user=self.reviewer
        )

        response = self.client.get(self.reviewer_url)

        self.assert_no_matching_leak(response)

    # T09 - Private response

    def test_matching_response_is_not_cached(self):

        response = self.get_president_response()

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "private", response["Cache-Control"]
        )

        self.assertIn(
            "no-store", response["Cache-Control"]
        )

    # T10 - Missing historical data

    def test_missing_audit_returns_null(self):

        self.audit.delete()

        response = self.get_president_response()

        self.assertEqual(response.status_code, 200)

        self.assertIsNone(
            response.data["assignments"][0][
                "matching_explanation"
            ]
        )

    # T11 - Historical scores remain unchanged

    def test_historical_scores_remain_unchanged(self):

        first_response = self.get_president_response()

        self.assertEqual(
            first_response.status_code, 200
        )

        first_explanation = first_response.data[
            "assignments"
        ][0]["matching_explanation"]

        # Add another assignment to change current workload

        another_submission = Submission.objects.create(
            event=self.event,
            theme=self.theme,
            submitted_by=self.author,
            title="Additional Scientific Article",
            abstract="Additional research",
            keywords="Artificial Intelligence",
            original_file="tests/other_original.pdf",
            anonymous_file="tests/other_anonymous.pdf",
            status=Submission.Status.UNDER_REVIEW
        )

        ReviewAssignment.objects.create(
            submission=another_submission,
            reviewer=self.reviewer_member,
            deadline=self.event.review_deadline,
            status=ReviewAssignment.Status.ASSIGNED
        )

        second_response = self.get_president_response()

        self.assertEqual(
            second_response.status_code, 200
        )

        second_explanation = second_response.data[
            "assignments"
        ][0]["matching_explanation"]

        self.assertEqual(
            first_explanation,
            second_explanation
        )