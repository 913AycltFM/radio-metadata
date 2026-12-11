import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch

import httpx
from fastapi.testclient import TestClient

from app import main


class FakeStreamContext:
    def __init__(self, response):
        self.response = response

    async def __aenter__(self):
        return self.response

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class NPRComposerInputTests(unittest.TestCase):
    def setUp(self):
        self.source = {
            "id": "npr-classical",
            "name": "NPR Classical",
            "input_type": "nprcomposer",
            "station_shortcode": "51892578e1c81d34d1474a5d",
            "station_id": "main_fm",
        }

    def response(self, payload, status=200):
        return httpx.Response(
            status,
            json=payload,
            request=httpx.Request(
                "GET",
                "https://api.composer.nprstations.org/v1/widget/51892578e1c81d34d1474a5d/now",
            ),
        )

    def client(self, response):
        client = Mock()
        client.stream = Mock(return_value=FakeStreamContext(response))
        return client

    def test_reads_current_song_program_artwork_and_millisecond_duration(self):
        payload = {
            "onNow": {
                "program": {
                    "name": "Classical WMHT",
                    "program_format": "Classical",
                    "program_id": "program-123",
                },
                "song": {
                    "trackName": "Impromptus",
                    "artistName": "John Novacek, piano",
                    "composerName": "Franz Schubert",
                    "collectionName": "First Light",
                    "_duration": 238000,
                    "artworkUrl100": "https://images.example/art.jpg",
                },
            }
        }
        client = self.client(self.response(payload))
        result = asyncio.run(main.read_npr_composer_input(client, self.source, record_history=False))

        self.assertTrue(result["online"])
        self.assertEqual(result["station_id"], "main_fm")
        self.assertEqual(result["title"], "Impromptus")
        self.assertEqual(result["artist"], "John Novacek, piano")
        self.assertEqual(result["album"], "First Light")
        self.assertEqual(result["duration"], 238)
        self.assertEqual(result["art"], "https://images.example/art.jpg")
        self.assertEqual(result["program_name"], "Classical WMHT")
        self.assertEqual(result["program_format"], "Classical")
        self.assertEqual(result["program_id"], "program-123")
        args, kwargs = client.stream.call_args
        self.assertEqual(args[0], "GET")
        self.assertIn("/v1/widget/51892578e1c81d34d1474a5d/now", args[1])
        self.assertEqual(kwargs["params"]["format"], "json")
        self.assertEqual(kwargs["params"]["style"], "v2")
        self.assertFalse(result.get("metadata_changed", False))

    def test_uses_program_name_when_no_song_is_current(self):
        client = self.client(self.response({
            "onNow": {"program": {"name": "Morning Edition", "program_format": "News"}}
        }))
        result = asyncio.run(main.read_npr_composer_input(client, self.source, record_history=False))
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Morning Edition")
        self.assertEqual(result["asset_type"], "Program")
        self.assertEqual(result["program_name"], "Morning Edition")

    def test_supports_legacy_track_response_shape(self):
        client = AsyncMock()
        client.get.return_value = self.response({
            "Track": {"name": "Legacy Track", "artistName": "Legacy Artist"}
        })
        result = asyncio.run(main.read_npr_composer_input(client, self.source, record_history=False))
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Legacy Track")
        self.assertEqual(result["artist"], "Legacy Artist")

    def test_reports_empty_composer_response(self):
        client = self.client(self.response({"onNow": {}}))
        result = asyncio.run(main.read_npr_composer_input(client, self.source, record_history=False))
        self.assertFalse(result["online"])
        self.assertIn("no current song or program", result["error"])

    def test_reports_http_errors(self):
        client = self.client(self.response({"error": "not found"}, status=404))
        result = asyncio.run(main.read_npr_composer_input(client, self.source, record_history=False))
        self.assertFalse(result["online"])
        self.assertTrue(result["error"])

    def test_input_connection_api_accepts_legacy_ucs_and_destination_station(self):
        client = TestClient(main.app)
        payload = {
            "name": "NPR Composer",
            "input_type": "nprcomposer",
            "station_shortcode": self.source["station_shortcode"],
            "station_id": "main_fm",
            "poll_interval_seconds": 15,
            "enabled": True,
        }
        fake = {
            "id": "connection-test", "name": "NPR Composer", "shortcode": "main_fm",
            "input_type": "nprcomposer", "online": True, "artist": "Composer",
            "title": "Test Track", "program_name": "Test Program",
        }
        with patch.object(main, "read_station", new=AsyncMock(return_value=fake)):
            response = client.post("/api/inputs/test", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["success"])
        self.assertEqual(response.json()["metadata"]["program_name"], "Test Program")

    def test_supports_snake_case_on_now_and_duration_seconds(self):
        client = AsyncMock()
        client.get.return_value = self.response({
            "on_now": {
                "song": {"title": "Snake Case Song", "artist": "Snake Case Artist", "duration": 201},
                "program": {"program_name": "Afternoon Music", "format": "Music"},
            }
        })
        result = asyncio.run(main.read_npr_composer_input(client, self.source, record_history=False))
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Snake Case Song")
        self.assertEqual(result["artist"], "Snake Case Artist")
        self.assertEqual(result["duration"], 201)
        self.assertEqual(result["program_name"], "Afternoon Music")
        self.assertEqual(result["program_format"], "Music")

    def test_uses_program_when_song_payload_is_not_an_object(self):
        client = AsyncMock()
        client.get.return_value = self.response({
            "onNow": {"song": [], "program": {"name": "All Things Considered"}}
        })
        result = asyncio.run(main.read_npr_composer_input(client, self.source, record_history=False))
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "All Things Considered")
        self.assertEqual(result["asset_type"], "Program")

    def test_rejects_oversized_response(self):
        client = self.client(httpx.Response(
            200,
            content=b" " * 524289,
            request=httpx.Request(
                "GET",
                "https://api.composer.nprstations.org/v1/widget/51892578e1c81d34d1474a5d/now",
            ),
        ))
        result = asyncio.run(main.read_npr_composer_input(client, self.source, record_history=False))
        self.assertFalse(result["online"])
        self.assertIn("exceeds 512 KiB", result["error"])

    def test_invalid_ucs_does_not_make_http_request(self):
        client = self.client(self.response({}))
        source = {**self.source, "station_shortcode": "not-a-valid-ucs"}
        result = asyncio.run(main.read_npr_composer_input(client, source, record_history=False))
        self.assertFalse(result["online"])
        self.assertIn("24 hexadecimal characters", result["error"])
        client.stream.assert_not_called()

    def test_reports_invalid_json_response(self):
        client = self.client(httpx.Response(
            200,
            content=b"not-json",
            request=httpx.Request(
                "GET",
                "https://api.composer.nprstations.org/v1/widget/51892578e1c81d34d1474a5d/now",
            ),
        ))
        result = asyncio.run(main.read_npr_composer_input(client, self.source, record_history=False))
        self.assertFalse(result["online"])
        self.assertTrue(result["error"])

    def test_rejects_invalid_ucs(self):
        client = TestClient(main.app)
        payload = {
            "name": "NPR Composer",
            "input_type": "nprcomposer",
            "station_shortcode": "not-a-ucs",
            "station_id": "main_fm",
            "poll_interval_seconds": 15,
        }
        response = client.post("/api/inputs/test", json=payload)
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
