import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class SearchableSongHistoryApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.entries = [{
            "id": 3, "station_id": "fm-main", "station_name": "Example FM",
            "shortcode": "example", "artist": "Example Artist", "title": "Example Song",
            "album": "Example Album", "artwork_url": "https://images.example/cover.jpg",
            "recorded_at": "2026-12-10T12:00:00+00:00",
        }]

    def test_admin_history_supports_search_and_pagination(self):
        with patch("app.main.search_song_history", return_value=(self.entries, 8)) as search:
            response = self.client.get("/api/history?q=Example&limit=10&offset=20&station_id=fm-main")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 8)
        self.assertEqual(response.json()["history"], self.entries)
        search.assert_called_once_with(query="Example", station_id="fm-main", limit=10, offset=20)

    def test_public_station_history_returns_search_results(self):
        with patch("app.main.search_song_history", return_value=(self.entries, 1)) as search:
            response = self.client.get("/api/public/history/fm-main?q=Artist&limit=5")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["station_id"], "fm-main")
        self.assertEqual(response.json()["history"][0]["title"], "Example Song")
        search.assert_called_once_with(query="Artist", station_id="fm-main", limit=5, offset=0)

    def test_public_history_rejects_invalid_station_id(self):
        response = self.client.get("/api/public/history/../../etc/passwd")
        self.assertIn(response.status_code, (400, 404))

    def test_public_history_limits_are_validated(self):
        response = self.client.get("/api/public/history/fm-main?limit=1000")
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
