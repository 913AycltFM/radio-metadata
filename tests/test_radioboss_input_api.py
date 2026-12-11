import unittest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app import main


class RadioBOSSInputApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.source = {
            "id": "radioboss-main", "name": "RadioBOSS Main",
            "input_type": "radioboss", "station_id": "main_fm",
            "webhook_secret_hash": main.hashlib.sha256(b"rb-secret").hexdigest(),
            "enabled": True,
        }


    def test_create_generates_one_time_token_and_stores_only_hash(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            response = self.client.post("/api/inputs", json={
                "name": "RadioBOSS Main",
                "input_type": "radioboss",
                "station_id": "main_fm",
            })
        self.assertEqual(response.status_code, 201, response.text)
        result = response.json()
        self.assertTrue(result["radioboss_token"])
        self.assertEqual(result["radioboss_url"], "/api/radioboss/radioboss-main")
        stored = save.call_args.args[0]
        self.assertEqual(
            stored["webhook_secret_hash"],
            main.hashlib.sha256(result["radioboss_token"].encode()).hexdigest(),
        )
        self.assertNotIn("radioboss_token", stored)

    def test_get_notification_accepts_metadata_and_dispatches(self):
        with patch("app.main.get_radioboss_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=True
        ), patch.object(main, "dispatch_metadata", new=AsyncMock()) as dispatch:
            response = self.client.get("/api/radioboss/radioboss-main", params={
                "token": "rb-secret", "artist": "Example Artist", "title": "Example Song",
                "album": "Example Album", "seconds": "215", "genre": "Pop",
                "showname": "Morning Show", "nextsong": "Next Song",
            })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["accepted"])
        dispatch.assert_awaited_once()
        metadata = dispatch.await_args.args[0]
        self.assertEqual(metadata["artist"], "Example Artist")
        self.assertEqual(metadata["title"], "Example Song")
        self.assertEqual(metadata["duration"], 215)
        self.assertEqual(metadata["asset_type"], "Pop")
        self.assertEqual(metadata["dj"], "Morning Show")
        self.assertEqual(metadata["next_title"], "Next Song")

    def test_post_accepts_urlencoded_notification(self):
        with patch("app.main.get_radioboss_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ):
            response = self.client.post(
                "/api/radioboss/radioboss-main?token=rb-secret",
                data="artist=Example+Artist&title=Example+Song&len=03%3A25",
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertFalse(response.json()["metadata_changed"])

    def test_post_accepts_json_notification(self):
        with patch("app.main.get_radioboss_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ):
            response = self.client.post(
                "/api/radioboss/radioboss-main?token=rb-secret",
                json={"artist": "Example Artist", "title": "Example Song"},
            )
        self.assertEqual(response.status_code, 200, response.text)

    def test_rejects_bad_token(self):
        with patch("app.main.get_radioboss_input", return_value=self.source):
            response = self.client.get("/api/radioboss/radioboss-main", params={
                "token": "wrong", "title": "Example Song",
            })
        self.assertEqual(response.status_code, 401)

    def test_rejects_disabled_source(self):
        with patch("app.main.get_radioboss_input", return_value={**self.source, "enabled": False}):
            response = self.client.get("/api/radioboss/radioboss-main", params={
                "token": "rb-secret", "title": "Example Song",
            })
        self.assertEqual(response.status_code, 404)

    def test_rejects_oversized_body_during_streaming(self):
        with patch("app.main.get_radioboss_input", return_value=self.source):
            response = self.client.post(
                "/api/radioboss/radioboss-main?token=rb-secret",
                headers={"Content-Type": "text/plain"},
                content=b"x" * 65537,
            )
        self.assertEqual(response.status_code, 413)

    def test_requires_title(self):
        with patch("app.main.get_radioboss_input", return_value=self.source):
            response = self.client.get("/api/radioboss/radioboss-main", params={
                "token": "rb-secret", "artist": "Example Artist",
            })
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
