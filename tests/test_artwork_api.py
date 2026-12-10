import unittest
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
        with patch("app.main.delete_artwork_entry", return_value=True) as remove:
            response = self.client.delete("/api/artwork/test-cover")
        self.assertEqual(response.status_code, 200)
        remove.assert_called_once_with("test-cover")

    def test_preview_artwork_match(self):
        with patch("app.main.list_artwork_entries", return_value=[self.entry]):
            response = self.client.post("/api/artwork/preview", json={
                "station_id": "fm1",
                "metadata": {"artist": "Artist", "title": "Song", "album": "", "art": ""},
            })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["matched"])


if __name__ == "__main__":
    unittest.main()
