import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class MergeProfilesApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"RADIO_METADATA_DB": os.path.join(self.temp.name, "merge.sqlite3")})
        self.env.start()
        self.inputs_patch = patch("app.main.list_inputs", return_value=[
            {"id": "primary", "name": "Primary"},
            {"id": "backup", "name": "Backup"},
            {"id": "artwork", "name": "Artwork"},
        ])
        self.inputs_patch.start()
        self.client_context = TestClient(main.app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        self.inputs_patch.stop()
        self.env.stop()
        self.temp.cleanup()

    def payload(self):
        return {
            "station_id": "main-fm",
            "source_ids": ["primary", "backup", "artwork"],
            "priorities": {
                "artist": ["primary", "backup"],
                "title": ["backup", "primary"],
            },
            "fallback": {"album": "Station music"},
        }

    def test_explicit_source_group_is_saved_and_returned(self):
        response = self.client.put("/api/merge/main-fm", json=self.payload())
        self.assertEqual(response.status_code, 200, response.text)
        profile = response.json()["profile"]
        self.assertEqual(profile["source_ids"], ["primary", "backup", "artwork"])
        self.assertEqual(profile["priorities"]["artist"], ["primary", "backup"])

        listed = self.client.get("/api/merge")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["profiles"][0]["source_ids"], ["primary", "backup", "artwork"])

    def test_rejects_unknown_source_group_member(self):
        payload = self.payload()
        payload["source_ids"] = ["primary", "missing"]
        response = self.client.put("/api/merge/main-fm", json=payload)
        self.assertEqual(response.status_code, 422)
        self.assertIn("missing", response.json()["detail"])

    def test_rejects_duplicate_source_group_members(self):
        payload = self.payload()
        payload["source_ids"] = ["primary", "primary"]
        response = self.client.put("/api/merge/main-fm", json=payload)
        self.assertEqual(response.status_code, 422)

    def test_rejects_priority_source_outside_explicit_group(self):
        payload = self.payload()
        payload["source_ids"] = ["primary", "backup"]
        payload["priorities"]["title"] = ["artwork"]
        response = self.client.put("/api/merge/main-fm", json=payload)
        self.assertEqual(response.status_code, 422)
        self.assertIn("artwork", response.json()["detail"])

    def test_merge_preview_uses_explicit_source_group(self):
        saved = self.client.put("/api/merge/main-fm", json=self.payload())
        self.assertEqual(saved.status_code, 200, saved.text)
        with patch.object(main, "latest_stations", [
            {"id": "primary", "artist": "Primary Artist", "title": "Primary Song"},
            {"id": "backup", "artist": "Backup Artist", "title": "Backup Song"},
            {"id": "artwork", "album": "Artwork Source Album"},
            {"id": "unrelated", "artist": "Unrelated Artist", "title": "Unrelated Song"},
        ]):
            preview = self.client.post("/api/merge/main-fm/preview")
        self.assertEqual(preview.status_code, 200, preview.text)
        result = preview.json()
        self.assertTrue(result["preview_only"])
        self.assertEqual(result["source_count"], 3)
        self.assertEqual(result["merged"]["artist"], "Primary Artist")
        self.assertEqual(result["merged"]["title"], "Backup Song")


if __name__ == "__main__":
    unittest.main()
