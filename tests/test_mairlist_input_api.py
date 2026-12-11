import hashlib
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from app import main


class MAirListInputApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.source = {
            "id": "mairlist-main", "name": "mAirList Main",
            "input_type": "mairlist", "station_id": "main_fm",
            "webhook_secret_hash": hashlib.sha256(b"ml-secret").hexdigest(),
            "enabled": True,
        }

    def test_post_form_fields_dispatches_metadata(self):
        with patch("app.main.get_mairlist_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=True
        ), patch.object(main, "dispatch_metadata", new=AsyncMock()) as dispatch:
            response = self.client.post(
                "/api/mairlist/mairlist-main?token=ml-secret",
                data={
                    "artist": "Example Artist", "title": "Example Song",
                    "album": "Example Album", "duration": "215",
                    "item_type": "Music", "listeners": "125",
                    "next_artist": "Next Artist", "next_title": "Next Song",
                },
            )
        self.assertEqual(response.status_code, 200, response.text)
        dispatch.assert_awaited_once()
        metadata = dispatch.await_args.args[0]
        self.assertEqual(metadata["artist"], "Example Artist")
        self.assertEqual(metadata["title"], "Example Song")
        self.assertEqual(metadata["album"], "Example Album")
        self.assertEqual(metadata["duration"], 215)
        self.assertEqual(metadata["asset_type"], "Music")
        self.assertEqual(metadata["listeners"], 125)
        self.assertEqual(metadata["next_title"], "Next Song")
        self.assertEqual(metadata["next_artist"], "Next Artist")

    def test_accepts_mAirList_logging_variables_as_field_names(self):
        with patch("app.main.get_mairlist_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ):
            response = self.client.post(
                "/api/mairlist/mairlist-main?token=ml-secret",
                data={"%a": "Artist", "%b": "Title", "%l": "180"},
            )
        self.assertEqual(response.status_code, 200, response.text)


    def test_accepts_multipart_form_data(self):
        with patch("app.main.get_mairlist_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ):
            response = self.client.post(
                "/api/mairlist/mairlist-main?token=ml-secret",
                files={
                    "artist": (None, "Multipart Artist"),
                    "title": (None, "Multipart Song"),
                    "album": (None, "Multipart Album"),
                },
            )
        self.assertEqual(response.status_code, 200, response.text)


    def test_accepts_token_in_post_form_body(self):
        with patch("app.main.get_mairlist_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ):
            response = self.client.post(
                "/api/mairlist/mairlist-main",
                data={"token": "ml-secret", "artist": "Artist", "title": "Title"},
            )
        self.assertEqual(response.status_code, 200, response.text)

    def test_accepts_json_and_bearer_token(self):
        with patch("app.main.get_mairlist_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ):
            response = self.client.post(
                "/api/mairlist/mairlist-main",
                json={"artist": "Artist", "title": "Title"},
                headers={"Authorization": "Bearer ml-secret"},
            )
        self.assertEqual(response.status_code, 200, response.text)

    def test_rejects_invalid_token(self):
        with patch("app.main.get_mairlist_input", return_value=self.source):
            response = self.client.post(
                "/api/mairlist/mairlist-main?token=bad",
                data={"title": "Title"},
            )
        self.assertEqual(response.status_code, 401)

    def test_rejects_disabled_input(self):
        with patch("app.main.get_mairlist_input", return_value={**self.source, "enabled": False}):
            response = self.client.post(
                "/api/mairlist/mairlist-main?token=ml-secret",
                data={"title": "Title"},
            )
        self.assertEqual(response.status_code, 404)

    def test_rejects_oversized_body_during_streaming(self):
        with patch("app.main.get_mairlist_input", return_value=self.source):
            response = self.client.post(
                "/api/mairlist/mairlist-main?token=ml-secret",
                headers={"Content-Type": "text/plain"},
                content=b"x" * 65537,
            )
        self.assertEqual(response.status_code, 413)

    def test_requires_title(self):
        with patch("app.main.get_mairlist_input", return_value=self.source):
            response = self.client.post(
                "/api/mairlist/mairlist-main?token=ml-secret",
                data={"artist": "Artist"},
            )
        self.assertEqual(response.status_code, 422)

    def test_create_generates_token_and_stores_hash(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            response = self.client.post("/api/inputs", json={
                "name": "mAirList Main", "input_type": "mairlist", "station_id": "main_fm",
            })
        self.assertEqual(response.status_code, 201, response.text)
        result = response.json()
        self.assertTrue(result["mairlist_token"])
        self.assertEqual(result["mairlist_url"], "/api/mairlist/mairlist-main")
        stored = save.call_args.args[0]
        self.assertEqual(
            stored["webhook_secret_hash"],
            hashlib.sha256(result["mairlist_token"].encode()).hexdigest(),
        )
        self.assertNotIn("mairlist_token", stored)


if __name__ == "__main__":
    unittest.main()
