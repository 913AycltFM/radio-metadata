import hashlib
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from app import main


class NextKastInputApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.source = {
            "id": "nextkast-main", "name": "NextKast Main",
            "input_type": "nextkast", "station_id": "main_fm",
            "webhook_secret_hash": hashlib.sha256(b"nk-secret").hexdigest(),
            "enabled": True,
        }

    def test_create_generates_one_time_token_and_stores_only_hash(self):
        async def run():
            with patch("app.main.list_inputs", return_value=[]), patch(
                "app.main.save_input", side_effect=lambda payload: payload
            ) as save:
                response = await main.create_input(main.InputCreate(
                    name="NextKast Main", input_type="nextkast", station_id="main_fm"
                ))
            self.assertTrue(response["nextkast_token"])
            self.assertEqual(response["nextkast_url"], "/api/nextkast/nextkast-main")
            stored = save.call_args.args[0]
            self.assertEqual(
                stored["webhook_secret_hash"],
                hashlib.sha256(response["nextkast_token"].encode()).hexdigest(),
            )
            self.assertNotIn("nextkast_token", stored)
        import asyncio
        asyncio.run(run())

    def test_get_accepts_nextkast_metadata_and_dispatches(self):
        with patch("app.main.get_nextkast_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=True
        ), patch.object(main, "dispatch_metadata", new=AsyncMock()) as dispatch:
            response = self.client.get("/api/nextkast/nextkast-main", params={
                "token": "nk-secret", "artist": "Example Artist", "title": "Example Song",
                "album": "Example Album", "duration": "03:25", "type": "Song",
                "year": "2025", "comments": "Test notes", "cart": "C123", "sequence": "42",
            })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["accepted"])
        dispatch.assert_awaited_once()
        metadata = dispatch.await_args.args[0]
        self.assertEqual(metadata["artist"], "Example Artist")
        self.assertEqual(metadata["title"], "Example Song")
        self.assertEqual(metadata["album"], "Example Album")
        self.assertEqual(metadata["duration"], 205)
        self.assertEqual(metadata["asset_type"], "Song")
        self.assertEqual(metadata["year"], "2025")
        self.assertEqual(metadata["notes"], "Test notes")
        self.assertEqual(metadata["record_id"], "C123")
        self.assertEqual(metadata["sequence"], "42")

    def test_get_supports_combined_artist_title_code(self):
        with patch("app.main.get_nextkast_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ):
            response = self.client.get("/api/nextkast/nextkast-main", params={
                "token": "nk-secret", "song": "Example Artist - Example Song",
            })
        self.assertEqual(response.status_code, 200, response.text)

    def test_post_accepts_json_payload_token_in_body(self):
        with patch("app.main.get_nextkast_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ):
            response = self.client.post(
                "/api/nextkast/nextkast-main",
                json={"token": "nk-secret", "artist": "Example Artist", "title": "Example Song"},
            )
        self.assertEqual(response.status_code, 200, response.text)

    def test_rejects_invalid_token(self):
        with patch("app.main.get_nextkast_input", return_value=self.source):
            response = self.client.get("/api/nextkast/nextkast-main", params={
                "token": "wrong", "title": "Example Song",
            })
        self.assertEqual(response.status_code, 401)

    def test_rejects_disabled_input(self):
        with patch("app.main.get_nextkast_input", return_value={**self.source, "enabled": False}):
            response = self.client.get("/api/nextkast/nextkast-main", params={
                "token": "nk-secret", "title": "Example Song",
            })
        self.assertEqual(response.status_code, 404)

    def test_rejects_oversized_body_during_streaming(self):
        with patch("app.main.get_nextkast_input", return_value=self.source):
            response = self.client.post(
                "/api/nextkast/nextkast-main?token=nk-secret",
                headers={"Content-Type": "text/plain"},
                content=b"x" * 65537,
            )
        self.assertEqual(response.status_code, 413)

    def test_requires_title(self):
        with patch("app.main.get_nextkast_input", return_value=self.source):
            response = self.client.get("/api/nextkast/nextkast-main", params={
                "token": "nk-secret", "artist": "Example Artist",
            })
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
