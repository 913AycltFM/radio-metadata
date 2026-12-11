import hashlib
import json
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app import main


class FakeReader:
    def __init__(self, payload: bytes):
        self.payload = payload

    async def read(self, size: int) -> bytes:
        payload, self.payload = self.payload[:size], self.payload[size:]
        return payload


class FakeWriter:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True

    async def wait_closed(self):
        return None


class MegaSegTcpInputTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.source = {
            "id": "megaseg-tcp",
            "name": "MegaSeg TCP",
            "input_type": "megaseg",
            "station_id": "main_fm",
            "webhook_secret_hash": hashlib.sha256(b"mega-secret").hexdigest(),
            "enabled": True,
        }

    async def test_tcp_json_payload_authenticates_and_dispatches_metadata(self):
        payload = {
            "Title": "TCP Song",
            "Artist": "TCP Artist",
            "Album": "TCP Album",
            "Duration": 215,
            "Token": "mega-secret",
        }
        reader = FakeReader(json.dumps(payload).encode("utf-8"))
        writer = FakeWriter()
        with patch("app.main.record_now_playing", return_value=True), patch.object(
            main, "dispatch_metadata", new=AsyncMock()
        ) as dispatch:
            await main.handle_megaseg_client(reader, writer, self.source)

        writer_closed = writer.closed
        self.assertTrue(writer_closed)
        dispatch.assert_awaited_once()
        metadata = dispatch.await_args.args[0]
        self.assertEqual(metadata["input_type"], "megaseg")
        self.assertEqual(metadata["station_id"], "main_fm")
        self.assertEqual(metadata["artist"], "TCP Artist")
        self.assertEqual(metadata["title"], "TCP Song")
        self.assertEqual(metadata["album"], "TCP Album")
        self.assertEqual(metadata["duration"], 215)

    async def test_tcp_json_accepts_escaped_quotes_and_backslashes(self):
        payload = {
            "Title": "24\\7 = Heaven",
            "Artist": 'Artist "One"',
            "Duration": 180,
            "Token": "mega-secret",
        }
        with patch("app.main.record_now_playing", return_value=True), patch.object(
            main, "dispatch_metadata", new=AsyncMock()
        ) as dispatch:
            await main.handle_megaseg_client(
                FakeReader(json.dumps(payload).encode("utf-8")), FakeWriter(), self.source
            )
        metadata = dispatch.await_args.args[0]
        self.assertEqual(metadata["title"], "24\\7 = Heaven")
        self.assertEqual(metadata["artist"], 'Artist "One"')

    async def test_tcp_rejects_invalid_token(self):
        payload = {"Title": "Song", "Token": "wrong"}
        with patch("app.main.record_now_playing") as record, patch.object(
            main, "dispatch_metadata", new=AsyncMock()
        ) as dispatch:
            await main.handle_megaseg_client(
                FakeReader(json.dumps(payload).encode("utf-8")), FakeWriter(), self.source
            )
        record.assert_not_called()
        dispatch.assert_not_awaited()

    async def test_tcp_rejects_malformed_json(self):
        with patch("app.main.record_now_playing") as record, patch.object(
            main, "dispatch_metadata", new=AsyncMock()
        ) as dispatch:
            await main.handle_megaseg_client(
                FakeReader(b'{"Title":'), FakeWriter(), self.source
            )
        record.assert_not_called()
        dispatch.assert_not_awaited()

    async def test_tcp_rejects_payload_over_64_kib(self):
        oversized = b" " * 65537
        with patch("app.main.record_now_playing") as record, patch.object(
            main, "dispatch_metadata", new=AsyncMock()
        ) as dispatch:
            await main.handle_megaseg_client(FakeReader(oversized), FakeWriter(), self.source)
        record.assert_not_called()
        dispatch.assert_not_awaited()

    async def test_edit_preserves_token_and_updates_listener_port(self):
        existing = {
            **self.source,
            "input_config": json.dumps({"megaseg_tcp_port": 9001}),
        }
        with patch("app.main.get_input", return_value=existing), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            response = main.app
            from fastapi.testclient import TestClient
            with TestClient(response) as client:
                result = client.put("/api/inputs/megaseg-tcp", json={
                    "name": "MegaSeg TCP",
                    "input_type": "megaseg",
                    "station_id": "main_fm",
                    "megaseg_tcp_port": 9010,
                })
        self.assertEqual(result.status_code, 200, result.text)
        saved = save.call_args.args[0]
        self.assertEqual(saved["webhook_secret_hash"], self.source["webhook_secret_hash"])
        self.assertEqual(json.loads(saved["input_config"])["megaseg_tcp_port"], 9010)

    async def test_tcp_requires_title(self):
        with self.assertRaises(HTTPException) as caught:
            await main.process_megaseg_values(
                self.source, {"Artist": "Artist", "Token": "mega-secret"}
            )
        self.assertEqual(caught.exception.status_code, 422)

    async def test_tcp_port_is_saved_in_input_configuration(self):
        item = main.InputCreate(
            name="MegaSeg TCP",
            input_type="megaseg",
            station_id="main_fm",
            megaseg_tcp_port=9010,
        )
        source = main.input_payload(item)
        self.assertEqual(json.loads(source["input_config"])["megaseg_tcp_port"], 9010)
        self.assertEqual(source["station_id"], "main_fm")


if __name__ == "__main__":
    unittest.main()
