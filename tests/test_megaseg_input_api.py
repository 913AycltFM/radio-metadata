import hashlib
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from app import main


class MegaSegInputApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.source = {
            "id": "megaseg-main", "name": "MegaSeg Main",
            "input_type": "megaseg", "station_id": "main_fm",
            "webhook_secret_hash": hashlib.sha256(b"mega-secret").hexdigest(),
            "enabled": True,
        }

    def test_get_send_to_server_query_dispatches_metadata(self):
        with patch("app.main.get_megaseg_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=True
        ), patch.object(main, "dispatch_metadata", new=AsyncMock()) as dispatch:
            response = self.client.get(
                "/api/megaseg/megaseg-main",
                params={
                    "token": "mega-secret", "artist": "Mega Artist",
                    "title": "Mega Song", "album": "Mega Album", "duration": "238",
                },
            )
        self.assertEqual(response.status_code, 200, response.text)
        dispatch.assert_awaited_once()
        metadata = dispatch.await_args.args[0]
        self.assertEqual(metadata["input_type"], "megaseg")
        self.assertEqual(metadata["station_id"], "main_fm")
        self.assertEqual(metadata["artist"], "Mega Artist")
        self.assertEqual(metadata["title"], "Mega Song")
        self.assertEqual(metadata["album"], "Mega Album")
        self.assertEqual(metadata["duration"], 238)

    def test_accepts_mega_seg_variable_names_case_insensitively(self):
        with patch("app.main.get_megaseg_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=True
        ), patch.object(main, "dispatch_metadata", new=AsyncMock()) as dispatch:
            response = self.client.get(
                "/api/megaseg/megaseg-main",
                params={
                    "token": "mega-secret", "%Artist%": "Artist",
                    "%Title%": "Title", "%Album%": "Album",
                    "%LengthSeconds%": "180",
                },
            )
        self.assertEqual(response.status_code, 200, response.text)
        metadata = dispatch.await_args.args[0]
        self.assertEqual(metadata["artist"], "Artist")
        self.assertEqual(metadata["title"], "Title")
        self.assertEqual(metadata["album"], "Album")
        self.assertEqual(metadata["duration"], 180)

    def test_accepts_post_json_with_bearer_token(self):
        with patch("app.main.get_megaseg_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ):
            response = self.client.post(
                "/api/megaseg/megaseg-main",
                json={"artist": "Post Artist", "title": "Post Title"},
                headers={"Authorization": "Bearer mega-secret"},
            )
        self.assertEqual(response.status_code, 200, response.text)

    def test_accepts_post_form_body_token(self):
        with patch("app.main.get_megaseg_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ):
            response = self.client.post(
                "/api/megaseg/megaseg-main",
                data={"token": "mega-secret", "artist": "Artist", "title": "Title"},
            )
        self.assertEqual(response.status_code, 200, response.text)

    def test_nowplaying_fallback_splits_artist_and_title(self):
        with patch("app.main.get_megaseg_input", return_value=self.source), patch(
            "app.main.record_now_playing", return_value=False
        ), patch.object(main, "dispatch_metadata", new=AsyncMock()):
            response = self.client.get(
                "/api/megaseg/megaseg-main",
                params={"token": "mega-secret", "nowplaying": "Fallback Artist - Fallback Song"},
            )
        self.assertEqual(response.status_code, 200, response.text)

    def test_rejects_invalid_token(self):
        with patch("app.main.get_megaseg_input", return_value=self.source):
            response = self.client.get(
                "/api/megaseg/megaseg-main",
                params={"token": "wrong", "title": "Title"},
            )
        self.assertEqual(response.status_code, 401)

    def test_rejects_disabled_input(self):
        with patch("app.main.get_megaseg_input", return_value={**self.source, "enabled": False}):
            response = self.client.get(
                "/api/megaseg/megaseg-main",
                params={"token": "mega-secret", "title": "Title"},
            )
        self.assertEqual(response.status_code, 404)

    def test_rejects_oversized_body_during_streaming(self):
        with patch("app.main.get_megaseg_input", return_value=self.source):
            response = self.client.post(
                "/api/megaseg/megaseg-main",
                headers={"Authorization": "Bearer mega-secret", "Content-Type": "text/plain"},
                content=b"x" * 65537,
            )
        self.assertEqual(response.status_code, 413)

    def test_requires_title(self):
        with patch("app.main.get_megaseg_input", return_value=self.source):
            response = self.client.get(
                "/api/megaseg/megaseg-main",
                params={"token": "mega-secret", "artist": "Artist"},
            )
        self.assertEqual(response.status_code, 422)

    def test_create_generates_token_and_stores_only_hash(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            response = self.client.post("/api/inputs", json={
                "name": "MegaSeg Main", "input_type": "megaseg", "station_id": "main_fm",
            })
        self.assertEqual(response.status_code, 201, response.text)
        result = response.json()
        self.assertTrue(result["megaseg_token"])
        self.assertEqual(result["megaseg_url"], "/api/megaseg/megaseg-main")
        stored = save.call_args.args[0]
        self.assertEqual(
            stored["webhook_secret_hash"],
            hashlib.sha256(result["megaseg_token"].encode()).hexdigest(),
        )
        self.assertNotIn("megaseg_token", stored)


if __name__ == "__main__":
    unittest.main()
