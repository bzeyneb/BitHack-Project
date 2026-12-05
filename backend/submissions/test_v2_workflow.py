from django.core.cache import cache

from . import test_anonymity_api
from .models import Submission, Review
from .serializers import (
    ReviewCreateSerializer,
    DecisionSerializer,
)


class V2SubmissionTests(test_anonymity_api.SmartAnonymityAPITests):

    def test_v2_abstract_over_300_words(self):

        payload = self.make_payload(
            "Research on network intrusion detection"
        )

        payload["abstract"] = " ".join(["research"] * 301)

        response = self.client.post(
            self.url,
            payload,
            format="multipart"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("abstract", response.data)
        self.assert_no_submission_created()

    def test_v2_abstract_exactly_300_words(self):

        payload = self.make_payload(
            "Research on network intrusion detection"
        )

        payload["abstract"] = " ".join(["research"] * 300)

        response = self.client.post(
            self.url,
            payload,
            format="multipart"
        )

        self.assertEqual(
            response.status_code, 201, response.data
        )

    def test_v2_language_and_format(self):

        payload = self.make_payload(
            "Research on network intrusion detection"
        )

        payload["language"] = "EN"
        payload["preferred_format"] = "POSTER"

        response = self.client.post(
            self.url,
            payload,
            format="multipart"
        )

        self.assertEqual(
            response.status_code, 201, response.data
        )

        submission = Submission.objects.get()

        self.assertEqual(submission.language, "EN")
        self.assertEqual(
            submission.preferred_format, "POSTER"
        )

    def test_v2_invalid_language(self):

        payload = self.make_payload(
            "Research on network intrusion detection"
        )

        payload["language"] = "XX"

        response = self.client.post(
            self.url,
            payload,
            format="multipart"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("language", response.data)

    def test_v2_invalid_format(self):

        payload = self.make_payload(
            "Research on network intrusion detection"
        )

        payload["preferred_format"] = "INVALID"

        response = self.client.post(
            self.url,
            payload,
            format="multipart"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("preferred_format", response.data)

    def test_v2_fourth_submission_rejected(self):

        for index in range(4):

            cache.clear()

            payload = self.make_payload(
                "Research on network intrusion detection"
            )

            payload["title"] = f"Scientific paper {index + 1}"

            response = self.client.post(
                self.url,
                payload,
                format="multipart"
            )

            expected = 201 if index < 3 else 400

            self.assertEqual(
                response.status_code,
                expected,
                response.data
            )

        self.assertEqual(Submission.objects.count(), 3)

    def test_v2_recommendation_required(self):

        serializer = ReviewCreateSerializer(data={
            "scores": {"Originalite": 80},
            "author_comment": "Good scientific contribution."
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("recommendation", serializer.errors)

    def test_v2_valid_recommendations(self):

        for recommendation in Review.Recommendation.values:

            serializer = ReviewCreateSerializer(data={
                "scores": {"Originalite": 80},
                "author_comment": "Good scientific contribution.",
                "recommendation": recommendation
            })

            self.assertTrue(
                serializer.is_valid(),
                serializer.errors
            )

    def test_v2_acceptance_requires_format(self):

        serializer = DecisionSerializer(data={
            "reason": "Motif de test", "decision": "ACCEPTED"
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("accepted_format", serializer.errors)

    def test_v2_acceptance_oral_and_poster(self):

        for presentation_format in ["ORAL", "POSTER"]:

            serializer = DecisionSerializer(data={
                "reason": "Motif de test", "decision": "ACCEPTED",
                "accepted_format": presentation_format
            })

            self.assertTrue(
                serializer.is_valid(),
                serializer.errors
            )

    def test_v2_rejection_cannot_have_format(self):

        serializer = DecisionSerializer(data={
            "reason": "Motif de test", "decision": "REJECTED",
            "accepted_format": "ORAL"
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("accepted_format", serializer.errors)


from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import Institution
from events.models import CommitteeMember
from core.models import AuditLog

from .models import ReviewAssignment
from .services import assign_reviewers
from .serializers import CommitteeSubmissionListSerializer
from .report_service import generate_anonymous_report


class V2ScientificWorkflowTests(
    test_anonymity_api.SmartAnonymityAPITests
):

    def test_v2_complete_scientific_workflow(self):

        User = get_user_model()

        # 1. Create a valid submission

        cache.clear()

        response = self.submit(
            "Research on network intrusion detection"
        )

        self.assertEqual(
            response.status_code, 201, response.data
        )

        submission = Submission.objects.get()

        # 2. Close submissions and open review period

        now = timezone.now()

        self.event.submission_start = now - timedelta(days=3)
        self.event.submission_deadline = now - timedelta(hours=1)
        self.event.review_deadline = now + timedelta(days=20)
        self.event.notification_date = now + timedelta(days=22)

        self.event.reviewers_per_paper = 2

        self.event.review_criteria = [
            {"name": "Originalite", "weight": 60},
            {"name": "Methodologie", "weight": 40}
        ]

        self.event.save()

        # 3. Create scientific committee president

        president = User.objects.create_user(
            username="v2_president"
        )

        CommitteeMember.objects.create(
            event=self.event,
            user=president,
            affiliation=self.institution,
            role=CommitteeMember.Role.PRESIDENT,
            invitation_status=(
                CommitteeMember.InvitationStatus.ACCEPTED
            )
        )

        # 4. Create three eligible reviewers

        for index in range(3):

            institution = Institution.objects.create(
                name=f"Reviewer University {index}",
                type=Institution.InstitutionType.UNIVERSITY
            )

            reviewer = User.objects.create_user(
                username=f"v2_reviewer_{index}",
                email=f"reviewer{index}@example.com"
            )

            CommitteeMember.objects.create(
                event=self.event,
                user=reviewer,
                affiliation=institution,
                role=CommitteeMember.Role.REVIEWER,
                expertise=(
                    "Artificial Intelligence, "
                    "Network Intrusion Detection"
                ),
                invitation_status=(
                    CommitteeMember.InvitationStatus.ACCEPTED
                )
            )

        # 5. Automatic reviewer assignment

        assign_reviewers(
            submission_id=submission.id,
            actor=president
        )

        assignments = list(
            ReviewAssignment.objects.filter(
                submission=submission
            ).order_by("id")
        )

        self.assertEqual(len(assignments), 2)

        submission.refresh_from_db()

        self.assertEqual(
            submission.status,
            Submission.Status.UNDER_REVIEW
        )

        for assignment in assignments:

            self.assertLessEqual(
                assignment.deadline,
                timezone.now() + timedelta(days=15)
            )

        print("PASS: Automatic assignment and 15-day deadline")

        # 6. Obtain a secure PDF link before conflict

        conflicted = assignments[0]

        self.client.force_authenticate(
            user=conflicted.reviewer.user
        )

        base_url = (
            f"/api/reviewer/assignments/{conflicted.id}/"
        )

        response = self.client.get(
            base_url + "download-link/"
        )

        self.assertEqual(
            response.status_code, 200, response.data
        )

        old_download_url = response.data["download_url"]

        # 7. Declare conflict of interest

        response = self.client.post(
            base_url + "declare-conflict/",
            {"reason": "Previous scientific collaboration"},
            format="json"
        )

        self.assertEqual(
            response.status_code, 200, response.data
        )

        self.assertTrue(
            response.data["replacement_success"],
            response.data
        )

        conflicted.refresh_from_db()

        self.assertEqual(
            conflicted.status,
            ReviewAssignment.Status.CONFLICT
        )

        self.assertIsNotNone(
            conflicted.conflict_declared_at
        )

        active_assignments = list(
            ReviewAssignment.objects.filter(
                submission=submission
            ).exclude(
                status=ReviewAssignment.Status.CONFLICT
            ).order_by("id")
        )

        self.assertEqual(len(active_assignments), 2)

        self.assertEqual(
            ReviewAssignment.objects.filter(
                submission=submission
            ).count(),
            3
        )

        self.assertNotIn(
            conflicted.reviewer_id,
            [a.reviewer_id for a in active_assignments]
        )

        print("PASS: Conflict and automatic replacement")

        # 8. Verify access revocation

        for endpoint in [
            "",
            "download-link/",
            "criteria/",
            "review/"
        ]:

            response = self.client.get(
                base_url + endpoint
            )

            self.assertEqual(
                response.status_code, 404
            )

        response = self.client.get(old_download_url)

        self.assertEqual(response.status_code, 404)

        print("PASS: Old reviewer access revoked")

        # 9. Submit two divergent reviews

        recommendations = [
            "ACCEPT_ORAL",
            "REJECT"
        ]

        scores = [90, 40]

        for index, assignment in enumerate(
            active_assignments
        ):

            self.client.force_authenticate(
                user=assignment.reviewer.user
            )

            response = self.client.post(
                f"/api/reviewer/assignments/{assignment.id}/review/",
                {
                    "scores": {
                        "Originalite": scores[index],
                        "Methodologie": scores[index]
                    },
                    "author_comment": "Scientific evaluation.",
                    "confidential_comment": "Private committee note.",
                    "recommendation": recommendations[index]
                },
                format="json"
            )

            self.assertEqual(
                response.status_code, 201, response.data
            )

        submission.refresh_from_db()

        self.assertEqual(
            submission.status,
            Submission.Status.REVIEWED
        )

        self.assertEqual(
            Review.objects.filter(
                assignment__submission=submission
            ).count(),
            2
        )

        # 10. Verify divergence detection

        result = CommitteeSubmissionListSerializer(
            submission
        ).data

        self.assertTrue(result["divergence_detected"])
        self.assertTrue(result["recommendations_complete"])
        self.assertEqual(float(result["score_gap"]), 50.0)
        self.assertEqual(float(result["average_score"]), 65.0)
        self.assertTrue(result["ready_for_decision"])

        print("PASS: Divergence detected without third review")

        # 11. Verify unauthorized decision is refused

        decision_url = (
            f"/api/committee/submissions/{submission.id}/decide/"
        )

        self.client.force_authenticate(user=self.author)

        response = self.client.post(
            decision_url,
            {
                "decision": "ACCEPTED",
                "accepted_format": "ORAL"
            },
            format="json"
        )

        self.assertIn(response.status_code, [403, 404])

        # 12. President makes the final decision

        self.client.force_authenticate(user=president)

        response = self.client.post(
            decision_url,
            {
                "decision": "ACCEPTED",
                "accepted_format": "ORAL",
                "reason": "Contribution pertinente"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code, 200, response.data
        )

        submission.refresh_from_db()

        self.assertEqual(
            submission.decision,
            Submission.Decision.ACCEPTED
        )

        self.assertEqual(submission.accepted_format, "ORAL")

        self.assertEqual(
            submission.status,
            Submission.Status.DECIDED
        )

        self.assertEqual(submission.decided_by, president)

        self.assertTrue(
            AuditLog.objects.filter(
                actor=president,
                action=AuditLog.Action.DECIDE,
                target_id=str(submission.id)
            ).exists()
        )

        print("PASS: Authorized final oral acceptance")

        # 13. Anonymous evaluation report

        report = generate_anonymous_report(
            submission_id=submission.id,
            actor=self.author
        )

        self.assertEqual(
            report["decision"]["accepted_format"],
            "ORAL"
        )

        self.assertEqual(len(report["reviews"]), 2)

        for review in report["reviews"]:

            self.assertNotIn("reviewer_name", review)
            self.assertNotIn("reviewer_id", review)
            self.assertNotIn("reviewer_institution", review)
            self.assertNotIn("confidential_comment", review)

        self.assertEqual(
            {
                review["recommendation"]
                for review in report["reviews"]
            },
            {"ACCEPT_ORAL", "REJECT"}
        )

        print("PASS: Anonymous scientific report")
        print("SUCCESS: Complete V2 scientific workflow")
