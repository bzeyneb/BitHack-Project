from django.core import mail
from django.template.loader import get_template
from django.test import SimpleTestCase

from core import emails


class EmailTemplateTests(SimpleTestCase):

    def test_every_template_renders_in_text_and_html(self):
        for name in emails.TEMPLATES:
            get_template(f"emails/{name}.html")
            text, html = emails.render("Titre", "Corps du message", template=name)
            self.assertIn("Corps du message", text)
            self.assertIn("Corps du message", html)

    def test_template_follows_the_situation(self):
        self.assertEqual(emails.choose("PAYMENT", "Paiement échoué"), "paiement_echoue")
        self.assertEqual(
            emails.choose("PAYMENT", "Inscription et paiement confirmés"),
            "paiement_confirme",
        )
        self.assertEqual(emails.choose("DECISION", "Programme scientifique modifie"), "programme")
        self.assertEqual(emails.choose("DOCUMENT", "Attestation disponible"), "attestation")
        self.assertEqual(emails.choose("SYSTEM", "Autre"), "general")

    def test_user_text_is_escaped_and_links_are_kept(self):
        message = emails.build(
            "a@example.org", "Sujet", "<script>x</script>",
            action_url="https://example.org/suite",
        )
        html = message.alternatives[0][0]
        self.assertNotIn("<script>", html)
        self.assertIn("https://example.org/suite", html)
        self.assertIn("https://example.org/suite", message.body)
        message.send()
        self.assertEqual(mail.outbox[-1].subject, "Sujet")
