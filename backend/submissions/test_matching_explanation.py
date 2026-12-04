from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.utils import timezone

from submissions.matching_explanation import (
    get_matching_explanation
)


class MatchingExplanationTests(SimpleTestCase):

    def setUp(self):
        self.assignment = SimpleNamespace(
            id=10,
            submission_id=20,
            reviewer_id=30,
            submission=SimpleNamespace(event_id=1)
        )

        self.details = {
            "submission_id": 20,
            "reviewer_id": 30,
            "similarity": 42.08,
            "workload": 1,
            "final_score": 44.46
        }

        self.recorded_at = timezone.now()

    def get_explanation(self, details):

        audit = SimpleNamespace(
            details=details,
            created_at=self.recorded_at
        )

        with patch(
            "submissions.matching_explanation.AuditLog.objects.filter"
        ) as mock_filter:

            mock_filter.return_value.order_by.return_value.first.return_value = audit

            return get_matching_explanation(
                self.assignment
            )

    def test_valid_historical_explanation(self):

        result = self.get_explanation(self.details)

        self.assertIsNotNone(result)
        self.assertEqual(
            result["scientific_similarity"], 42.08
        )
        self.assertEqual(
            result["workload_at_assignment"], 1
        )
        self.assertEqual(
            result["workload_score"], 50.0
        )
        self.assertEqual(
            result["final_score"], 44.46
        )
        self.assertTrue(result["historical"])
        self.assertFalse(result["fallback_used"])

    def test_weights(self):

        result = self.get_explanation(self.details)

        self.assertEqual(
            result["weights"],
            {"similarity": 70, "workload": 30}
        )

    def test_fallback_assignment(self):

        details = {
            **self.details,
            "similarity": 0,
            "workload": 0,
            "final_score": 30
        }

        result = self.get_explanation(details)

        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["relevance"], "FALLBACK")

    def test_missing_audit_log(self):

        with patch(
            "submissions.matching_explanation.AuditLog.objects.filter"
        ) as mock_filter:

            mock_filter.return_value.order_by.return_value.first.return_value = None

            result = get_matching_explanation(
                self.assignment
            )

        self.assertIsNone(result)

    def test_wrong_submission(self):

        details = {
            **self.details,
            "submission_id": 999
        }

        self.assertIsNone(
            self.get_explanation(details)
        )

    def test_wrong_reviewer(self):

        details = {
            **self.details,
            "reviewer_id": 999
        }

        self.assertIsNone(
            self.get_explanation(details)
        )

    def test_negative_workload(self):

        details = {
            **self.details,
            "workload": -1
        }

        self.assertIsNone(
            self.get_explanation(details)
        )

    def test_invalid_similarity(self):

        details = {
            **self.details,
            "similarity": 150
        }

        self.assertIsNone(
            self.get_explanation(details)
        )

    def test_invalid_final_score(self):

        details = {
            **self.details,
            "final_score": -10
        }

        self.assertIsNone(
            self.get_explanation(details)
        )

    def test_missing_required_field(self):

        details = self.details.copy()
        del details["similarity"]

        self.assertIsNone(
            self.get_explanation(details)
        )

    def test_non_finite_similarity(self):

        details = {
            **self.details,
            "similarity": float("nan")
        }

        self.assertIsNone(
            self.get_explanation(details)
        )

    def test_invalid_audit_details(self):

        self.assertIsNone(
            self.get_explanation("invalid data")
        )