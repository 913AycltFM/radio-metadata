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
