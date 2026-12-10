import unittest
from unittest.mock import patch

from app.outputs import deliver_output


class FakeResponse:
    status_code = 200
    is_success = True
    text = "OK"


class FakeClient:
    calls = []

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return FakeResponse()


class StreamingServerOutputTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        FakeClient.calls = []

    async def test_icecast_uses_mount_metadata_endpoint_and_basic_auth(self):
        with patch("app.outputs.httpx.AsyncClient", FakeClient):
            result = await deliver_output({
                "transport": "icecast", "url": "https://radio.example:8443",
                "server_username": "source-admin", "server_password": "secret",
                "mount": "/live.mp3",
            }, {"artist": "Example Artist", "title": "Example Track"})
        self.assertTrue(result["success"])
        url, kwargs = FakeClient.calls[0]
        self.assertEqual(url, "https://radio.example:8443/admin/metadata")
        self.assertEqual(kwargs["params"], {
            "mount": "/live.mp3", "mode": "updinfo",
            "song": "Example Artist - Example Track", "charset": "UTF-8",
        })
        self.assertEqual(kwargs["auth"], ("source-admin", "secret"))

    async def test_shoutcast_uses_admin_cgi_and_stream_id(self):
        with patch("app.outputs.httpx.AsyncClient", FakeClient):
            result = await deliver_output({
                "transport": "shoutcast", "url": "https://radio.example",
                "server_password": "secret", "stream_id": 2,
            }, {"artist": "Example Artist", "title": "Example Track"})
        self.assertTrue(result["success"])
        url, kwargs = FakeClient.calls[0]
        self.assertEqual(url, "https://radio.example/admin.cgi")
        self.assertEqual(kwargs["params"], {
            "sid": "2", "mode": "updinfo",
            "song": "Example Artist - Example Track", "pass": "secret",
        })
        self.assertIsNone(kwargs["auth"])

    async def test_streaming_server_requires_credentials_and_track(self):
        result = await deliver_output({
            "transport": "icecast", "url": "https://radio.example",
            "mount": "/live", "server_password": "",
        }, {"title": ""})
        self.assertFalse(result["success"])
        self.assertIn("password", result["message"].lower())


if __name__ == "__main__":
    unittest.main()
