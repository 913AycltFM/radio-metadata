import unittest
from unittest.mock import patch

from app.outputs import check_streaming_server, deliver_output


class FakeResponse:
    def __init__(self, status_code=200, text="OK"):
        self.status_code = status_code
        self.is_success = 200 <= status_code < 400
        self.text = text


class FakeClient:
    calls = []
    responses = []

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.responses:
            return self.responses.pop(0)
        return FakeResponse(text="<iceresponse><message>Metadata update successful</message><return>1</return></iceresponse>")


class StreamingServerOutputTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        FakeClient.calls = []
        FakeClient.responses = []

    async def test_connection_check_confirms_reachability_without_sending_credentials(self):
        FakeClient.responses = [FakeResponse(401, "Unauthorized")]
        with patch("app.outputs.httpx.AsyncClient", FakeClient):
            result = await check_streaming_server({
                "transport": "icecast", "url": "https://radio.example:8443",
                "server_username": "admin", "server_password": "secret",
                "mount": "/live.mp3",
            })
        self.assertTrue(result["success"])
        self.assertTrue(result["reachable"])
        self.assertEqual(result["status_code"], 401)
        self.assertIn("does not verify credentials", result["message"])
        url, kwargs = FakeClient.calls[0]
        self.assertEqual(url, "https://radio.example:8443")
        self.assertNotIn("auth", kwargs)
        self.assertNotIn("params", kwargs)

    async def test_connection_check_reports_server_errors_as_reachable_but_unhealthy(self):
        FakeClient.responses = [FakeResponse(503, "Unavailable")]
        with patch("app.outputs.httpx.AsyncClient", FakeClient):
            result = await check_streaming_server({
                "transport": "shoutcast", "url": "https://radio.example",
                "server_password": "secret", "stream_id": 1,
            })
        self.assertFalse(result["success"])
        self.assertTrue(result["reachable"])
        self.assertEqual(result["status_code"], 503)

    async def test_connection_check_rejects_non_streaming_transport(self):
        result = await check_streaming_server({"transport": "http", "url": "https://example.com"})
        self.assertFalse(result["success"])
        self.assertFalse(result["reachable"])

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

    async def test_icecast_retries_transient_server_error_then_confirms_update(self):
        FakeClient.responses = [
            FakeResponse(503, "temporarily unavailable"),
            FakeResponse(200, "<iceresponse><message>Metadata update successful</message><return>1</return></iceresponse>"),
        ]
        with patch("app.outputs.httpx.AsyncClient", FakeClient):
            result = await deliver_output({
                "transport": "icecast", "url": "https://radio.example",
                "server_username": "admin", "server_password": "secret",
                "mount": "/live.mp3",
            }, {"artist": "Artist", "title": "Track"})
        self.assertTrue(result["success"], result["message"])
        self.assertEqual(len(FakeClient.calls), 2)

    async def test_icecast_does_not_treat_http_200_mount_rejection_as_success(self):
        FakeClient.responses = [
            FakeResponse(200, "<iceresponse><message>Mountpoint will not accept URL updates</message><return>1</return></iceresponse>")
        ]
        with patch("app.outputs.httpx.AsyncClient", FakeClient):
            result = await deliver_output({
                "transport": "icecast", "url": "https://radio.example",
                "server_username": "admin", "server_password": "secret",
                "mount": "/live.ogg",
            }, {"artist": "Artist", "title": "Track"})
        self.assertFalse(result["success"])
        self.assertIn("codec", result["message"].lower())

    async def test_streaming_server_requires_credentials_and_track(self):
        result = await deliver_output({
            "transport": "icecast", "url": "https://radio.example",
            "mount": "/live", "server_password": "",
        }, {"title": ""})
        self.assertFalse(result["success"])
        self.assertIn("password", result["message"].lower())


if __name__ == "__main__":
    unittest.main()
