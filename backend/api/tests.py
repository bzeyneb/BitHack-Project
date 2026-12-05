from django.test import TestCase

from .openapi import OPERATIONS, build, routes


class OpenApiTests(TestCase):

    def test_every_route_is_documented_and_nothing_is_invented(self):
        served = {f"{method} {path}" for method, path in routes()}
        self.assertEqual(sorted(served - set(OPERATIONS)), [], "non documentées")
        self.assertEqual(sorted(set(OPERATIONS) - served), [], "inexistantes")

    def test_payment_mock_is_described(self):
        paths = build()["paths"]
        webhook = paths["/api/payments/webhook/"]["post"]
        schema = webhook["requestBody"]["content"]["application/json"]["schema"]
        self.assertEqual(
            sorted(schema["required"]), ["order", "reference", "signature", "status"]
        )
        self.assertIn("/api/payments/satim/{token}/", paths)
        self.assertIn("/api/payments/registrations/{reference}/checkout/", paths)

    def test_bodies_come_from_the_serializers(self):
        decide = build()["paths"]["/api/committee/submissions/{pk}/decide/"]["post"]
        schema = decide["requestBody"]["content"]["application/json"]["schema"]
        self.assertIn("reason", schema["required"])

    def test_pages_are_public(self):
        page = self.client.get("/api/docs/")
        self.assertContains(page, "swagger-ui-bundle.js")
        data = self.client.get("/api/docs/openapi.json").json()
        self.assertEqual(data["openapi"], "3.0.3")
