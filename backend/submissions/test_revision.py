from django.utils import timezone

from . import test_anonymity_api
from .models import Submission, SubmissionRevision


class RevisionTests(test_anonymity_api.SmartAnonymityAPITests):

    def revised(self):
        payload = self.make_payload("Research on network intrusion detection")
        response = self.client.post(self.url, payload, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        submission = Submission.objects.get()
        Submission.objects.filter(pk=submission.pk).update(
            status="DECIDED", decision="MINOR_REVISION",
            decided_by=submission.submitted_by, decided_at=timezone.now(),
        )
        submission.refresh_from_db()
        return submission

    def send(self, submission, text="Research on network intrusion detection, revised"):
        payload = self.make_payload(text)
        return self.client.post(
            f"/api/submissions/{submission.pk}/revision/",
            {
                "original_file": payload["original_file"],
                "anonymous_file": payload["anonymous_file"],
                "note": "Corrections demandées apportées",
            },
            format="multipart",
        )

    def test_revision_keeps_history_and_reopens_the_decision(self):
        submission = self.revised()
        previous = submission.anonymous_file.name
        self.assertTrue(
            self.client.get(f"/api/submissions/{submission.pk}/").data["can_revise"]
        )
        response = self.send(submission)
        self.assertEqual(response.status_code, 200, response.data)
        submission.refresh_from_db()
        self.assertEqual(
            (submission.version, submission.status, submission.decision),
            (2, "REVIEWED", "PENDING"),
        )
        self.assertNotEqual(submission.anonymous_file.name, previous)
        self.assertEqual(SubmissionRevision.objects.get().anonymous_file, previous)

    def test_revision_is_refused_without_a_request(self):
        submission = self.revised()
        self.assertEqual(self.send(submission).status_code, 200)
        self.assertEqual(self.send(submission).status_code, 400)
        self.assertEqual(SubmissionRevision.objects.count(), 1)
