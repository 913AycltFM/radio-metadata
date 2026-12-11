import asyncio
import unittest
from unittest.mock import AsyncMock, Mock

from app import main


class AzuraCastResponseShapeTests(unittest.TestCase):
    def setUp(self):
        self.source = {
            "id": "azuracast-main",
            "name": "Main Station",
            "input_type": "azuracast",
            "base_url": "https://radio.example.com",
            "station_shortcode": "main_fm",
        }

    def run_reader(self, payload):
        response = Mock()
        response.json.return_value = payload
        response.raise_for_status.return_value = None
        client = AsyncMock()
        client.get.return_value = response
        result = asyncio.run(main.read_station(client, self.source, record_history=False))
        return result

    def test_rejects_non_object_top_level_response(self):
        result = self.run_reader(["unexpected"])
        self.assertFalse(result["online"])
        self.assertIn("must be a JSON object", result["error"])

    def test_rejects_non_object_nested_now_playing_data(self):
        result = self.run_reader({"now_playing": ["unexpected"]})
        self.assertFalse(result["online"])
        self.assertIn("now_playing data must be a JSON object", result["error"])

    def test_rejects_non_object_nested_song_data(self):
        result = self.run_reader({"now_playing": {"song": ["unexpected"]}})
        self.assertFalse(result["online"])
        self.assertIn("current song data must be a JSON object", result["error"])

    def test_reads_valid_now_playing_response(self):
        result = self.run_reader({
            "is_online": True,
            "now_playing": {
                "song": {"artist": "Test Artist", "title": "Test Track", "album": "Test Album"},
                "elapsed": 12,
                "remaining": 180,
            },
            "live": {"is_live": False},
            "listeners": {"current": 15},
            "playing_next": {"song": {"title": "Next Track"}},
        })
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Test Artist")
        self.assertEqual(result["title"], "Test Track")
        self.assertEqual(result["next_title"], "Next Track")
        self.assertEqual(result["listeners"], 15)


if __name__ == "__main__":
    unittest.main()
