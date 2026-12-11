import json
import unittest

from app.main import InputCreate, input_payload, read_icecast_input


class FakeResponse:
    def __init__(self, payload, content=None):
        self.payload = payload
        self.content = content if content is not None else json.dumps(payload).encode()

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def aiter_bytes(self):
        for offset in range(0, len(self.content), 8192):
            yield self.content[offset:offset + 8192]


class FakeStreamClient:
    def __init__(self, response):
        self.response = response
        self.stream_calls = []

    def stream(self, method, url, **kwargs):
        self.stream_calls.append((method, url, kwargs))
        return self.response


class IcecastInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_json_configuration_returns_offline_error(self):
        source = json.loads('{"id":"icecast-main","name":"Icecast Main","base_url":"https://example.com/status-json.xsl","input_type":"icecast"}')
        source["input_config"] = "{invalid"
        result = await read_icecast_input(FakeStreamClient([]), source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        source = json.loads('{"id":"icecast-main","name":"Icecast Main","base_url":"https://example.com/status-json.xsl","input_type":"icecast"}')
        source["input_config"] = "[]"
        result = await read_icecast_input(FakeStreamClient([]), source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    def make_source(self, mountpoint="/main.mp3"):
        return {
            "id": "icecast-main",
            "name": "Icecast Main",
            "base_url": "https://radio.example.com:8443/status-json.xsl",
            "input_config": json.dumps({"icecast_mountpoint": mountpoint}),
        }

    async def test_reads_selected_mountpoint_and_splits_artist_title(self):
        response = FakeResponse({
            "icestats": {
                "source": [
                    {"listenurl": "http://radio.example.com:8000/hd2", "title": "Other Artist - Other Song", "listeners": 2},
                    {"listenurl": "http://radio.example.com:8000/main.mp3", "title": "Example Artist - Example Track", "listeners": "27"},
                ]
            }
        })
        client = FakeStreamClient(response)
        result = await read_icecast_input(client, self.make_source(), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Example Artist")
        self.assertEqual(result["title"], "Example Track")
        self.assertEqual(result["listeners"], 27)
        self.assertEqual(client.stream_calls[0][0:2], ("GET", "https://radio.example.com:8443/status-json.xsl"))

    async def test_reads_explicit_artist_and_title_from_single_source_object(self):
        response = FakeResponse({
            "icestats": {
                "source": {
                    "listenurl": "http://radio.example.com:8000/main.mp3",
                    "artist": "Explicit Artist",
                    "title": "Explicit Track",
                    "listeners": 9,
                }
            }
        })
        client = FakeStreamClient(response)
        result = await read_icecast_input(client, self.make_source(), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Explicit Artist")
        self.assertEqual(result["title"], "Explicit Track")
        self.assertEqual(result["listeners"], 9)

    async def test_inactive_mountpoint_returns_clear_error(self):
        response = FakeResponse({"icestats": {"source": [
            {"listenurl": "http://radio.example.com:8000/other", "title": "Artist - Track"}
        ]}})
        client = FakeStreamClient(response)
        result = await read_icecast_input(client, self.make_source(), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("/main.mp3", result["error"])

    async def test_rejects_missing_current_title(self):
        response = FakeResponse({"icestats": {"source": {
            "listenurl": "http://radio.example.com:8000/main.mp3",
            "listeners": 4,
        }}})
        client = FakeStreamClient(response)
        result = await read_icecast_input(client, self.make_source(), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("no current song title", result["error"])

    async def test_rejects_oversized_status_response(self):
        response = FakeResponse({}, content=b"x" * 262145)
        client = FakeStreamClient(response)
        result = await read_icecast_input(client, self.make_source(), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("256 KiB", result["error"])

    def test_input_configuration_requires_mountpoint_and_saves_it(self):
        with self.assertRaises(ValueError):
            InputCreate(
                name="Icecast",
                input_type="icecast",
                base_url="https://radio.example.com/status-json.xsl",
            )
        item = InputCreate(
            name="Icecast Main",
            input_type="icecast",
            base_url="https://radio.example.com/status-json.xsl",
            icecast_mountpoint="/main.mp3",
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "https://radio.example.com/status-json.xsl")
        self.assertEqual(config["icecast_mountpoint"], "/main.mp3")


    async def test_ignores_non_object_source_entries_and_matches_mount_field(self):
        response = FakeResponse({"icestats": {"source": [
            None,
            "not-a-source-object",
            {"mount": "/main.mp3", "title": "Artist - Track"},
        ]}})
        client = FakeStreamClient(response)
        result = await read_icecast_input(client, self.make_source(), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Artist")
        self.assertEqual(result["title"], "Track")

    async def test_missing_listener_count_does_not_mark_valid_metadata_offline(self):
        response = FakeResponse({"icestats": {"source": {
            "listenurl": "http://radio.example.com:8000/main.mp3",
            "title": "Artist - Track",
        }}})
        client = FakeStreamClient(response)
        result = await read_icecast_input(client, self.make_source(), record_history=False)
        self.assertTrue(result["online"])
        self.assertIsNone(result["listeners"])

    async def test_non_object_status_payload_returns_inactive_result(self):
        response = FakeResponse(["unexpected", "array"])
        client = FakeStreamClient(response)
        result = await read_icecast_input(client, self.make_source(), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])


if __name__ == "__main__":
    unittest.main()
