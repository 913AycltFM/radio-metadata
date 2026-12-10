import unittest

from pydantic import ValidationError

from app.main import LetsEncryptRequest


class LetsEncryptValidationTests(unittest.TestCase):
    def test_domain_is_normalized(self):
        request = LetsEncryptRequest(domain=" Metadata.Example.COM ", email="ops@example.com")
        self.assertEqual(request.domain, "metadata.example.com")

    def test_rejects_invalid_domains(self):
        for domain in ("localhost", "https://example.com", "-bad.example.com", "bad..example.com"):
            with self.subTest(domain=domain):
                with self.assertRaises(ValidationError):
                    LetsEncryptRequest(domain=domain, email="ops@example.com")

    def test_accepts_domain_with_subdomain_and_hyphen(self):
        request = LetsEncryptRequest(domain="radio-meta.example.com", email="ops@example.com")
        self.assertEqual(request.domain, "radio-meta.example.com")

    def test_rejects_invalid_email(self):
        with self.assertRaises(ValidationError):
            LetsEncryptRequest(domain="metadata.example.com", email="not-an-email")


if __name__ == "__main__":
    unittest.main()
