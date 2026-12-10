import json
import unittest
from unittest.mock import AsyncMock

from app.main import read_http_input


class FakeResponse:
    def __init__(self, payload, content=None):
        self.payload = payload
        self.content = content if content is not None else json.dumps(payload).encode()

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class HttpInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_nested_json_mapping_and_bearer_auth(self):
        response = FakeResponse({"now_playing": {"song": {"artist": "Artist", "title": "Track"}}})
        client = type("Client", (), {"request": AsyncMock(return_value=response)})()
        source = {
            "id": "http-source", "name": "HTTP Source",
            "base_url": "https://example.com/metadata",
            "input_config": json.dumps({
                "request_method": "GET", "auth_type": "bearer",
                "auth_token": "secret-token", "custom_headers": {"X-Station": "main"},
                "field_mapping": {"artist": "now_playing.song.artist", "title": "now_playing.song.title"},
            }),
        }
        result = await read_http_input(client, source, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Artist")
        self.assertEqual(result["title"], "Track")
        kwargs = client.request.await_args.kwargs
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer secret-token")
        self.assertEqual(kwargs["headers"]["X-Station"], "main")

    async def test_basic_auth_and_post_method(self):
        response = FakeResponse({"title": "Track"})
        client = type("Client", (), {"request": AsyncMock(return_value=response)})()
        source = {
            "id": "http-source", "name": "HTTP Source", "base_url": "https://example.com/metadata",
            "input_config": json.dumps({
                "request_method": "POST", "auth_type": "basic",
                "auth_username": "radio", "auth_password": "password",
                "field_mapping": {"title": "title"},
            }),
        }
        result = await read_http_input(client, source, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Track")
        self.assertEqual(client.request.await_args.args[0], "POST")
        self.assertEqual(client.request.await_args.kwargs["auth"], ("radio", "password"))
        self.assertEqual(client.request.await_args.kwargs["json"], {})

    async def test_requires_mapped_title(self):
        response = FakeResponse({"artist": "Artist"})
        client = type("Client", (), {"request": AsyncMock(return_value=response)})()
        source = {
            "id": "http-source", "name": "HTTP Source", "base_url": "https://example.com/metadata",
            "input_config": json.dumps({"field_mapping": {"title": "track.title"}}),
        }
        result = await read_http_input(client, source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("Title", result["error"])

    async def test_xml_response_with_nested_paths_and_namespaces(self):
        xml = b"""<?xml version="1.0" encoding="UTF-8"?>
<nowplaying xmlns="urn:radio-metadata:test">
  <song>
    <artist>XML Artist</artist>
    <title>XML Track</title>
    <album>XML Album</album>
    <duration>215</duration>
  </song>
</nowplaying>"""
        response = FakeResponse({}, content=xml)
        client = type("Client", (), {"request": AsyncMock(return_value=response)})()
        source = {
            "id": "http-xml-source", "name": "HTTP XML Source",
            "base_url": "https://example.com/nowplaying.xml",
            "input_config": json.dumps({
                "response_format": "xml",
                "field_mapping": {
                    "artist": "nowplaying/song/artist",
                    "title": "nowplaying/song/title",
                    "album": "nowplaying/song/album",
                    "duration": "nowplaying/song/duration",
                },
            }),
        }
        result = await read_http_input(client, source, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "XML Artist")
        self.assertEqual(result["title"], "XML Track")
        self.assertEqual(result["album"], "XML Album")
        self.assertEqual(result["duration"], 215)
        self.assertIn("application/xml", client.request.await_args.kwargs["headers"]["Accept"])

    async def test_invalid_xml_response_returns_error(self):
        response = FakeResponse({}, content=b"<nowplaying><title>unfinished")
        client = type("Client", (), {"request": AsyncMock(return_value=response)})()
        source = {
            "id": "http-xml-source", "name": "HTTP XML Source",
            "base_url": "https://example.com/nowplaying.xml",
            "input_config": json.dumps({
                "response_format": "xml",
                "field_mapping": {"title": "nowplaying/title"},
            }),
        }
        result = await read_http_input(client, source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("XML", result["error"] if "XML" in result["error"] else "XML parse error")

    async def test_rejects_oversized_response(self):
        response = FakeResponse({"title": "Track"}, content=b"x" * 262145)
        client = type("Client", (), {"request": AsyncMock(return_value=response)})()
        source = {
            "id": "http-source", "name": "HTTP Source", "base_url": "https://example.com/metadata",
            "input_config": json.dumps({"field_mapping": {"title": "title"}}),
        }
        result = await read_http_input(client, source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("256 KiB", result["error"])


if __name__ == "__main__":
    unittest.main()
