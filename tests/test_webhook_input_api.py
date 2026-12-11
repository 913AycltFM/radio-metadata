import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app import main


class WebhookInputApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.source = {
            "id": "example-webhook",
            "name": "Example Automation",
            "input_type": "webhook",
            "station_id": "main_fm",
            "webhook_secret_hash": main.hashlib.sha256(b"test-secret").hexdigest(),
            "enabled": True,
        }

    def test_webhook_accepts_authenticated_metadata_and_dispatches_change(self):
        with patch("app.main.get_webhook_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=True
        ), patch.object(main, "dispatch_metadata", new=AsyncMock()) as dispatch:
            response = self.client.post(
                "/api/webhooks/example-webhook",
                headers={"Authorization": "Bearer test-secret"},
                json={
                    "artist": "Example Artist",
                    "title": "Example Song",
                    "album": "Example Album",
                    "artwork_url": "https://example.com/cover.jpg",
                    "duration": 215,
                },
            )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["accepted"])
        self.assertTrue(response.json()["metadata_changed"])
        dispatch.assert_awaited_once()
        metadata = dispatch.await_args.args[0]
        self.assertEqual(metadata["id"], "example-webhook")
        self.assertEqual(metadata["shortcode"], "main_fm")
        self.assertEqual(metadata["title"], "Example Song")
        self.assertEqual(metadata["art"], "https://example.com/cover.jpg")

    def test_webhook_rejects_invalid_token(self):
        with patch("app.main.get_webhook_input", return_value=self.source):
            response = self.client.post(
                "/api/webhooks/example-webhook",
                headers={"X-Radio-Metadata-Token": "wrong"},
                json={"title": "Example Song"},
            )
        self.assertEqual(response.status_code, 401)

    def test_webhook_rejects_disabled_input(self):
        source = {**self.source, "enabled": False}
        with patch("app.main.get_webhook_input", return_value=source):
            response = self.client.post(
                "/api/webhooks/example-webhook",
                headers={"Authorization": "Bearer test-secret"},
                json={"title": "Example Song"},
            )
        self.assertEqual(response.status_code, 404)

    def test_webhook_requires_json_content_type(self):
        with patch("app.main.get_webhook_input", return_value=self.source):
            response = self.client.post(
                "/api/webhooks/example-webhook",
                headers={
                    "Authorization": "Bearer test-secret",
                    "Content-Type": "text/plain",
                },
                content="title=Example",
            )
        self.assertEqual(response.status_code, 415)

    def test_rejects_oversized_body_during_streaming(self):
        with patch("app.main.get_webhook_input", return_value=self.source):
            response = self.client.post(
                "/api/webhooks/example-webhook",
                headers={"Authorization": "Bearer test-secret", "Content-Type": "application/json"},
                content=b" " * 65537,
            )
        self.assertEqual(response.status_code, 413)

    def test_webhook_requires_a_title(self):
        with patch("app.main.get_webhook_input", return_value=self.source):
            response = self.client.post(
                "/api/webhooks/example-webhook",
                headers={"Authorization": "Bearer test-secret"},
                json={"artist": "Example Artist"},
            )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
