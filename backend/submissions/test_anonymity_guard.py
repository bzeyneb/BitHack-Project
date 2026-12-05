from io import BytesIO
from types import SimpleNamespace

from django.test import SimpleTestCase
from django.core.files.uploadedfile import SimpleUploadedFile

from reportlab.pdfgen import canvas
from rest_framework.exceptions import ValidationError

from .anonymity_guard import (
    analyze_anonymity,
    calculate_sha256,
)


def make_pdf(text, filename="test.pdf"):
    """
    Generate a temporary PDF entirely in memory.
    """

    buffer = BytesIO()

    pdf = canvas.Canvas(buffer)

    if text:
        pdf.drawString(50, 750, text)

    pdf.showPage()
    pdf.save()

    return SimpleUploadedFile(
        filename,
        buffer.getvalue(),
        content_type="application/pdf"
    )


class SmartAnonymityGuardTests(SimpleTestCase):

    def setUp(self):

        self.authors = [
            {
                "full_name": "Alice Demo",
                "email": "alice@example.com",
                "institution": SimpleNamespace(
                    name="Universite Badji Mokhtar"
                )
            }
        ]

        self.original = make_pdf(
            "Alice Demo - alice@example.com",
            "original.pdf"
        )

    def analyze(self, text):

        anonymous = make_pdf(
            text,
            "anonymous.pdf"
        )

        return analyze_anonymity(
            original_file=self.original,
            anonymous_file=anonymous,
            authors=self.authors
        )

    # T01 - Clean anonymous PDF

    def test_clean_anonymous_pdf(self):

        result = self.analyze(
            "Deep Learning for Intrusion Detection"
        )

        self.assertEqual(result["risk_level"], "LOW")
        self.assertEqual(result["findings_count"], 0)
        self.assertFalse(result["identical_files"])

    # T02 - Identical files

    def test_identical_files(self):

        anonymous = SimpleUploadedFile(
            "anonymous.pdf",
            self.original.read(),
            content_type="application/pdf"
        )

        self.original.seek(0)

        result = analyze_anonymity(
            original_file=self.original,
            anonymous_file=anonymous,
            authors=self.authors
        )

        self.assertTrue(result["identical_files"])
        self.assertEqual(result["risk_level"], "HIGH")

        types = [
            finding["type"]
            for finding in result["findings"]
        ]

        self.assertIn("IDENTICAL_FILES", types)

    # T03 - Author name detected

    def test_author_name_detected(self):

        result = self.analyze(
            "Research by Alice Demo"
        )

        self.assertEqual(result["risk_level"], "HIGH")

        self.assertEqual(
            result["findings"][0]["type"],
            "AUTHOR_NAME"
        )

    # T04 - Author email detected

    def test_author_email_detected(self):

        result = self.analyze(
            "Contact: alice@example.com"
        )

        self.assertEqual(result["risk_level"], "HIGH")

        self.assertEqual(
            result["findings"][0]["type"],
            "AUTHOR_EMAIL"
        )

    # T05 - Institution detected

    def test_affiliation_detected(self):

        result = self.analyze(
            "Universite Badji Mokhtar"
        )

        self.assertEqual(result["risk_level"], "MEDIUM")

        self.assertEqual(
            result["findings"][0]["type"],
            "AUTHOR_AFFILIATION"
        )

    # T06 - Multiple identity leaks

    def test_multiple_identity_leaks(self):

        result = self.analyze(
            "Alice Demo - alice@example.com - "
            "Universite Badji Mokhtar"
        )

        self.assertEqual(result["risk_level"], "HIGH")
        self.assertEqual(result["findings_count"], 3)

    # T07 - Case and accent normalization

    def test_case_and_accent_normalization(self):

        self.authors[0]["full_name"] = "Élise Martin"

        result = self.analyze(
            "Research by ELISE MARTIN"
        )

        self.assertEqual(result["risk_level"], "HIGH")

        self.assertEqual(
            result["findings"][0]["type"],
            "AUTHOR_NAME"
        )

    # T08 - PDF without readable text

    def test_pdf_without_text(self):

        with self.assertRaises(ValidationError):
            self.analyze("")

    # T09 - Invalid PDF

    def test_invalid_pdf(self):

        invalid_pdf = SimpleUploadedFile(
            "invalid.pdf",
            b"This is not a valid PDF",
            content_type="application/pdf"
        )

        with self.assertRaises(ValidationError):

            analyze_anonymity(
                original_file=self.original,
                anonymous_file=invalid_pdf,
                authors=self.authors
            )

    # T10 - File pointers are restored

    def test_file_pointers_restored(self):

        anonymous = make_pdf(
            "Anonymous scientific research"
        )

        calculate_sha256(self.original)

        self.assertEqual(self.original.tell(), 0)

        analyze_anonymity(
            original_file=self.original,
            anonymous_file=anonymous,
            authors=self.authors
        )

        

        self.assertEqual(self.original.tell(), 0)
        self.assertEqual(anonymous.tell(), 0)

            # T11 - Undeclared email address

    def test_undeclared_email_detected(self):

        result = self.analyze(
            "Contact: researcher@university.edu"
        )

        self.assertEqual(result["risk_level"], "MEDIUM")

        self.assertIn(
            "UNDECLARED_EMAIL",
            [item["type"] for item in result["findings"]]
        )

    # T12 - Author email in PDF metadata

    def test_author_email_in_metadata(self):

        buffer = BytesIO()

        pdf = canvas.Canvas(buffer)
        pdf.setAuthor("alice@example.com")
        pdf.drawString(50, 750, "Anonymous research")
        pdf.showPage()
        pdf.save()

        anonymous = SimpleUploadedFile(
            "anonymous.pdf",
            buffer.getvalue(),
            content_type="application/pdf"
        )

        result = analyze_anonymity(
            original_file=self.original,
            anonymous_file=anonymous,
            authors=self.authors
        )

        self.assertEqual(result["risk_level"], "HIGH")

        self.assertIn(
            "METADATA_IDENTITY",
            [item["type"] for item in result["findings"]]
        )

    # T13 - Author name in PDF metadata

    def test_author_name_in_metadata(self):

        buffer = BytesIO()

        pdf = canvas.Canvas(buffer)
        pdf.setAuthor("Alice Demo")
        pdf.drawString(50, 750, "Anonymous research")
        pdf.showPage()
        pdf.save()

        anonymous = SimpleUploadedFile(
            "anonymous.pdf",
            buffer.getvalue(),
            content_type="application/pdf"
        )

        result = analyze_anonymity(
            original_file=self.original,
            anonymous_file=anonymous,
            authors=self.authors
        )

        self.assertEqual(result["risk_level"], "HIGH")

        self.assertIn(
            "METADATA_IDENTITY",
            [item["type"] for item in result["findings"]]
        )

    # T14 - ORCID identifier

    def test_orcid_detected(self):

        result = self.analyze(
            "ORCID: 0000-0002-1825-0097"
        )

        self.assertEqual(result["risk_level"], "MEDIUM")

        self.assertIn(
            "ORCID_IDENTIFIER",
            [item["type"] for item in result["findings"]]
        )

