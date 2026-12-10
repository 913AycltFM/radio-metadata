import base64
import hashlib
import hmac
import json
import unittest
from unittest.mock import AsyncMock, patch

from app.inputs.acrcloud import acrcloud_signature, recognize_stream
from app.main import InputCreate, input_payload


class ACRCloudInputTests(unittest.IsolatedAsyncioTestCase):
    def test_signature_matches_acrcloud_protocol_v1(self):
        timestamp = "1760000000"
        message = "\n".join((
            "POST", "/v1/identify", "project-key", "audio", "1", timestamp,
        ))
        expected = base64.b64encode(
            hmac.new(b"project-secret", message.encode("ascii"), hashlib.sha1).digest()
        ).decode("ascii")
        self.assertEqual(acrcloud_signature("project-key", "project-secret", timestamp), expected)

    def test_input_configuration_keeps_credentials_server_side(self):
        item = InputCreate(
            name="ACRCloud Main Stream",
            input_type="acrcloud",
            audio_url="https://stream.example.com/live.mp3",
            acrcloud_host="identify-eu-west-1.acrcloud.com",
            acrcloud_access_key="project-key",
            acrcloud_access_secret="project-secret",
            poll_interval_seconds=60,
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "https://stream.example.com/live.mp3")
        self.assertEqual(config["acrcloud_host"], "identify-eu-west-1.acrcloud.com")
        self.assertEqual(config["acrcloud_access_key"], "project-key")
        self.assertEqual(config["acrcloud_access_secret"], "project-secret")
        self.assertEqual(config["acrcloud_sample_seconds"], 10)

    def test_acrcloud_requires_at_least_thirty_second_poll_interval(self):
        with self.assertRaises(ValueError):
            InputCreate(
                name="ACRCloud Main Stream",
                input_type="acrcloud",
                audio_url="https://stream.example.com/live.mp3",
                acrcloud_host="identify-eu-west-1.acrcloud.com",
                acrcloud_access_key="project-key",
                acrcloud_access_secret="project-secret",
                poll_interval_seconds=15,
            )

    async def test_recognizes_track_and_returns_normalized_metadata(self):
        source = {
            "id": "acr-main", "name": "ACRCloud Main",
            "base_url": "https://stream.example.com/live.mp3",
            "input_config": json.dumps({
                "acrcloud_host": "identify-eu-west-1.acrcloud.com",
                "acrcloud_access_key": "project-key",
                "acrcloud_access_secret": "project-secret",
                "acrcloud_sample_seconds": 10,
            }),
        }
        response = unittest.mock.Mock()
        response.raise_for_status = unittest.mock.Mock()
        response.json = unittest.mock.Mock(return_value={
            "status": {"code": 0, "msg": "Success"},
            "metadata": {"music": [{
                "title": "Recognized Song",
                "artists": [{"name": "Recognized Artist"}],
                "album": {"name": "Recognized Album"},
            }]},
        })
        client = unittest.mock.Mock()
        client.post = AsyncMock(return_value=response)
        with patch("app.inputs.acrcloud.capture_audio_sample", new=AsyncMock(return_value=b"fake-mp3")):
            result = await recognize_stream(client, source, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["recognition_status"], "matched")
        self.assertEqual(result["artist"], "Recognized Artist")
        self.assertEqual(result["title"], "Recognized Song")
        self.assertEqual(result["album"], "Recognized Album")
        client.post.assert_awaited_once()
        self.assertEqual(client.post.await_args.args[0], "https://identify-eu-west-1.acrcloud.com/v1/identify")
        self.assertEqual(client.post.await_args.kwargs["data"]["data_type"], "audio")

    async def test_no_match_does_not_create_a_track(self):
        source = {
            "id": "acr-main", "name": "ACRCloud Main",
            "base_url": "https://stream.example.com/live.mp3",
            "input_config": json.dumps({
                "acrcloud_host": "identify-eu-west-1.acrcloud.com",
                "acrcloud_access_key": "project-key",
                "acrcloud_access_secret": "project-secret",
            }),
        }
        response = unittest.mock.Mock()
        response.raise_for_status = unittest.mock.Mock()
        response.json = unittest.mock.Mock(return_value={"status": {"code": 1001, "msg": "No result"}})
        client = unittest.mock.Mock()
        client.post = AsyncMock(return_value=response)
        with patch("app.inputs.acrcloud.capture_audio_sample", new=AsyncMock(return_value=b"fake-mp3")):
            result = await recognize_stream(client, source, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["recognition_status"], "no_match")
        self.assertNotIn("title", result)


if __name__ == "__main__":
    unittest.main()
