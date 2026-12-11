import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main
from app.metadata.artwork import apply_artwork, preview_artwork


class ArtworkMatchingTests(unittest.TestCase):
    def test_exact_artist_and_album_match(self):
        entries = [{
            "id": "album-cover", "name": "Album Cover", "station_id": "*",
            "artist_match": "Example Artist", "album_match": "Example Album",
            "match_type": "exact", "artwork_url": "https://images.example/cover.jpg",
            "priority": 100, "replace_existing": False, "enabled": True,
        }]
        result = apply_artwork({"artist": "example artist", "album": "EXAMPLE ALBUM", "art": ""}, entries)
        self.assertEqual(result["art"], "https://images.example/cover.jpg")
        self.assertEqual(result["artwork_library_id"], "album-cover")

    def test_existing_art_is_preserved_unless_override_is_enabled(self):
        entry = {
            "id": "override", "name": "Override", "station_id": "*",
            "artist_match": "Artist", "album_match": "", "match_type": "exact",
            "artwork_url": "https://images.example/cover.jpg", "priority": 1,
            "replace_existing": False, "enabled": True,
        }
        original = {"artist": "Artist", "album": "", "art": "https://source.example/original.jpg"}
        self.assertEqual(apply_artwork(original, [entry])["art"], original["art"])
        entry["replace_existing"] = True
        self.assertEqual(apply_artwork(original, [entry])["art"], entry["artwork_url"])

    def test_station_specific_entry_wins_over_global_entry(self):
        base = {
            "name": "Global", "station_id": "*", "artist_match": "Artist",
            "album_match": "", "match_type": "exact", "priority": 1,
            "replace_existing": True, "enabled": True,
        }
        specific = {**base, "id": "specific", "name": "Specific", "station_id": "fm1",
                    "artwork_url": "https://images.example/specific.jpg"}
        global_entry = {**base, "id": "global", "artwork_url": "https://images.example/global.jpg"}
        result = apply_artwork({"id": "input1", "station_id": "fm1", "artist": "Artist", "art": ""}, [global_entry, specific])
        self.assertEqual(result["artwork_library_id"], "specific")

    def test_manual_artist_album_matching_normalizes_accents_and_punctuation(self):
        entries = [{
            "id": "normalized", "name": "Normalized", "station_id": "*",
            "artist_match": "Beyonce", "album_match": "Renaissance",
            "match_type": "exact", "artwork_url": "https://images.example/cover.jpg",
            "priority": 100, "replace_existing": False, "enabled": True,
        }]
        result = apply_artwork({"artist": "Beyoncé", "album": "RENAISSANCE!", "art": ""}, entries)
        self.assertEqual(result["artwork_library_id"], "normalized")

    def test_contains_matching_uses_normalized_artist_and_album_text(self):
        entry = {
            "id": "contains", "name": "Contains", "station_id": "*",
            "artist_match": "Beyonce", "album_match": "Renais",
            "match_type": "contains", "artwork_url": "https://images.example/cover.jpg",
            "priority": 100, "replace_existing": False, "enabled": True,
        }
        result = apply_artwork({"artist": "Beyoncé feat. Guest", "album": "Renaissance (Deluxe)", "art": ""}, [entry])
        self.assertEqual(result["artwork_library_id"], "contains")

    def test_preview_does_not_mutate_input(self):
        metadata = {"artist": "Artist", "album": "", "art": ""}
        result = preview_artwork(metadata, [])
        self.assertFalse(result["matched"])
        self.assertNotIn("artwork_library_id", metadata)


class ArtworkApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.entry = {
            "id": "test-cover", "name": "Test Cover", "station_id": "*",
            "artist_match": "Artist", "album_match": "", "match_type": "exact",
            "artwork_url": "https://images.example/cover.jpg", "priority": 100,
            "replace_existing": False, "enabled": True,
        }

    def test_list_artwork_entries(self):
        with patch("app.main.list_artwork_entries", return_value=[self.entry]):
            response = self.client.get("/api/artwork")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)

    def test_create_artwork_entry(self):
        with patch("app.main.get_artwork_entry", return_value=None), patch(
            "app.main.save_artwork_entry", side_effect=lambda value: value
        ):
            response = self.client.post("/api/artwork", json={k: v for k, v in self.entry.items() if k != "id"})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["entry"]["artwork_url"], self.entry["artwork_url"])

    def test_rejects_entry_without_match_fields(self):
        invalid = {k: v for k, v in self.entry.items() if k not in {"id", "artist_match"}}
        response = self.client.post("/api/artwork", json=invalid)
        self.assertEqual(response.status_code, 422)

    def test_rejects_non_http_artwork_url(self):
        invalid = {k: v for k, v in self.entry.items() if k != "id"}
        invalid["artwork_url"] = "file:///etc/passwd"
        response = self.client.post("/api/artwork", json=invalid)
        self.assertEqual(response.status_code, 422)

    def test_delete_artwork_entry(self):
        with patch("app.main.get_artwork_entry", return_value=self.entry), patch("app.main.delete_artwork_entry", return_value=True) as remove:
            response = self.client.delete("/api/artwork/test-cover")
        self.assertEqual(response.status_code, 200)
        remove.assert_called_once_with("test-cover")

    def test_upload_and_serve_persistent_artwork_image(self):
        png = bytes.fromhex("89504e470d0a1a0a") + b"test-image-data"
        with tempfile.TemporaryDirectory() as folder, patch.object(main, "ARTWORK_DIR", Path(folder)):
            uploaded = self.client.post("/api/artwork/upload", content=png, headers={"Content-Type": "image/png"})
            self.assertEqual(uploaded.status_code, 200, uploaded.text)
            payload = uploaded.json()
            self.assertTrue(payload["artwork_url"].endswith("/artwork/" + payload["filename"]))
            stored = Path(folder) / payload["filename"]
            self.assertEqual(stored.read_bytes(), png)
            served = self.client.get("/artwork/" + payload["filename"])
            self.assertEqual(served.status_code, 200)
            self.assertEqual(served.content, png)
            self.assertEqual(served.headers["content-type"], "image/png")
            self.assertEqual(served.headers["x-content-type-options"], "nosniff")

    def test_upload_rejects_unsupported_or_mismatched_image(self):
        unsupported = self.client.post("/api/artwork/upload", content=b"not-an-image", headers={"Content-Type": "image/svg+xml"})
        mismatch = self.client.post("/api/artwork/upload", content=b"not-a-png", headers={"Content-Type": "image/png"})
        self.assertEqual(unsupported.status_code, 415)
        self.assertEqual(mismatch.status_code, 422)

    def test_upload_rejects_files_over_eight_megabytes(self):
        oversized = b"\\x89PNG\\r\\n\\x1a\\n" + (b"x" * (8 * 1024 * 1024))
        response = self.client.post("/api/artwork/upload", content=oversized, headers={"Content-Type": "image/png"})
        self.assertEqual(response.status_code, 413)

    def test_delete_artwork_entry_removes_unreferenced_uploaded_file(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(main, "ARTWORK_DIR", Path(folder)), patch(
            "app.main.get_artwork_entry", return_value={**self.entry, "artwork_url": "https://radio.example/artwork/" + ("a" * 32) + ".png"}
        ), patch("app.main.delete_artwork_entry", return_value=True), patch("app.main.list_artwork_entries", return_value=[]):
            filename = ("a" * 32) + ".png"
            (Path(folder) / filename).write_bytes(b"image")
            response = self.client.delete("/api/artwork/test-cover")
            self.assertEqual(response.status_code, 200)
            self.assertFalse((Path(folder) / filename).exists())

    def test_preview_artwork_match(self):
        with patch("app.main.list_artwork_entries", return_value=[self.entry]):
            response = self.client.post("/api/artwork/preview", json={
                "station_id": "fm1",
                "metadata": {"artist": "Artist", "title": "Song", "album": "", "art": ""},
            })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["matched"])

    def test_artwork_library_search_and_status_filter(self):
        entries = [self.entry, {**self.entry, "id": "disabled", "name": "Other", "enabled": False}]
        with patch("app.main.list_artwork_entries", return_value=entries):
            response = self.client.get("/api/artwork?q=test&enabled=true")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.json()["entries"]], ["test-cover"])

    def test_artwork_duplicate_detection(self):
        entries = [self.entry, {**self.entry, "id": "second", "name": "Second"}]
        with patch("app.main.list_artwork_entries", return_value=entries):
            response = self.client.get("/api/artwork/duplicates")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(len(response.json()["groups"][0]["entries"]), 2)

    def test_artwork_export(self):
        with patch("app.main.list_artwork_entries", return_value=[self.entry]):
            response = self.client.get("/api/artwork/export")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["format"], "radio-metadata-artwork-library")
        self.assertEqual(response.json()["entries"][0]["id"], "test-cover")

    def test_artwork_import_rejects_oversized_json_body(self):
        response = self.client.post(
            "/api/artwork/import",
            content=b" " * (2 * 1024 * 1024 + 1),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)

    def test_artwork_bulk_import_skips_existing_ids_and_reports_invalid_rows(self):
        with patch("app.main.get_artwork_entry", side_effect=lambda entry_id: self.entry if entry_id == "test-cover" else None), patch(
            "app.main.save_artwork_entry", side_effect=lambda value: value
        ) as save:
            response = self.client.post("/api/artwork/import", json={"entries": [
                {k: v for k, v in self.entry.items() if k != "id"},
                {"name": "Invalid", "artwork_url": "file:///invalid"},
                {**{k: v for k, v in self.entry.items() if k != "id"}, "name": "New Entry"},
            ]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["created"], 1)
        self.assertEqual(response.json()["skipped"], 1)
        self.assertEqual(len(response.json()["errors"]), 1)
        save.assert_called_once()


if __name__ == "__main__":
    unittest.main()
