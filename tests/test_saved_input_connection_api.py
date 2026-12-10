import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app import main


class SavedInputConnectionApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)

    def test_saved_input_connection_test_does_not_write_history(self):
        source = {
            "id": "test-station", "name": "Test Station", "input_type": "azuracast",
            "base_url": "https://radio.example.com", "station_shortcode": "example_fm",
            "enabled": True, "poll_interval_seconds": 15,
        }
        result = {
            "id": source["id"], "name": source["name"], "shortcode": source["station_shortcode"],
            "input_type": "azuracast", "online": True, "artist": "Example Artist",
            "title": "Example Song", "received_at": "2026-12-10T12:00:00+00:00",
        }
        with patch("app.database.get_input", return_value=source), patch.object(
            main, "read_station", new=AsyncMock(return_value=result)
        ) as read:
            response = self.client.post("/api/inputs/test-station/test")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["success"])
        self.assertEqual(response.json()["metadata"]["title"], "Example Song")
        read.assert_awaited_once()
        self.assertFalse(read.await_args.kwargs["record_history"])

    def test_saved_input_connection_test_returns_404_for_unknown_input(self):
        with patch("app.database.get_input", return_value=None):
            response = self.client.post("/api/inputs/missing/test")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
