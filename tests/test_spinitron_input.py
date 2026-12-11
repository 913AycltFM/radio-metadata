import asyncio
import json
import unittest

import httpx

from app.main import InputCreate, read_spinitron_input


class SpinitronInputTests(unittest.TestCase):
    def test_invalid_json_configuration_returns_offline_error(self):
        source = dict(self.source, input_config="{invalid")
        result = self.run_reader(lambda request: httpx.Response(200, json={"items": []}), source)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    def test_non_object_configuration_returns_clear_error(self):
        source = dict(self.source, input_config="[]")
        result = self.run_reader(lambda request: httpx.Response(200, json={"items": []}), source)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    def setUp(self):
        self.source = {
            "id": "spinitron-main",
            "name": "Community Radio",
            "input_type": "spinitron",
            "base_url": "https://spinitron.com/api",
            "station_id": "main_fm",
            "input_config": json.dumps({"spinitron_api_key": "station-api-key"}),
        }

    def run_reader(self, handler, source=None, record_history=False):
        async def run():
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                return await read_spinitron_input(
                    client, source or self.source, record_history=record_history
                )
        return asyncio.run(run())

    def test_reads_latest_spin_with_bearer_auth(self):
        requests = []
        def handler(request):
            requests.append(request)
            return httpx.Response(200, json={"items": [{
                "id": 12345,
                "artist": "Test Artist",
                "song": "Test Song",
                "release": "Test Album",
                "label": "Test Label",
                "start": "2026-12-11T12:30:00-05:00",
                "timezone": "America/New_York",
            }]})
        result = self.run_reader(handler)
        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["artist"], "Test Artist")
        self.assertEqual(result["title"], "Test Song")
        self.assertEqual(result["album"], "Test Album")
        self.assertEqual(result["label"], "Test Label")
        self.assertEqual(result["spin_id"], 12345)
        self.assertEqual(requests[0].url.path, "/api/spins")
        self.assertEqual(requests[0].url.params["count"], "1")
        self.assertEqual(requests[0].headers["Authorization"], "Bearer station-api-key")

    def test_no_spins_is_a_clear_offline_error(self):
        result = self.run_reader(lambda request: httpx.Response(200, json={"items": []}))
        self.assertFalse(result["online"])
        self.assertIn("no recent spins", result["error"])

    def test_missing_artist_or_song_is_rejected(self):
        result = self.run_reader(lambda request: httpx.Response(200, json={"items": [{"artist": "", "song": "Test"}]}))
        self.assertFalse(result["online"])
        self.assertIn("missing its song title or artist", result["error"])

    def test_rejects_oversized_response_while_streaming(self):
        result = self.run_reader(
            lambda request: httpx.Response(200, content=b" " * 524289)
        )
        self.assertFalse(result["online"])
        self.assertIn("exceeds 512 KiB", result["error"])

    def test_rejects_unexpected_response_shape(self):
        result = self.run_reader(lambda request: httpx.Response(200, json={"spins": []}))
        self.assertFalse(result["online"])
        self.assertIn("expected spins items list", result["error"])

    def test_connection_test_path_can_skip_song_history(self):
        result = self.run_reader(
            lambda request: httpx.Response(200, json={"items": [{"artist": "A", "song": "B"}]}),
            record_history=False,
        )
        self.assertTrue(result["online"])
        self.assertNotIn("metadata_changed", result)

    def test_rejects_non_official_api_host(self):
        source = {**self.source, "base_url": "https://example.com/api"}
        result = self.run_reader(lambda request: self.fail("No request should be made"), source=source)
        self.assertFalse(result["online"])
        self.assertIn("must be https://spinitron.com/api", result["error"])

    def test_configuration_requires_key_station_and_thirty_second_poll(self):
        with self.assertRaises(ValueError):
            InputCreate(name="Spinitron", input_type="spinitron", station_id="main_fm")
        with self.assertRaises(ValueError):
            InputCreate(name="Spinitron", input_type="spinitron", station_id="main_fm",
                        spinitron_api_key="key", poll_interval_seconds=15)
        valid = InputCreate(name="Spinitron", input_type="spinitron", station_id="main_fm",
                            spinitron_api_key="key", poll_interval_seconds=30)
        self.assertEqual(valid.input_type, "spinitron")


if __name__ == "__main__":
    unittest.main()
