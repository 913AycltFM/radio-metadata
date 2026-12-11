import json
import unittest
from unittest.mock import AsyncMock, patch

from app.main import read_tcp_input


class FakeReader:
    def __init__(self, line):
        self.line = line

    async def readline(self):
        return self.line


class FakeWriter:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True

    async def wait_closed(self):
        return None


class TcpInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_json_configuration_returns_offline_error(self):
        result = await read_tcp_input({
            "id": "tcp-source", "name": "TCP Source",
            "input_config": "{not valid json",
        }, record_history=False)
        self.assertFalse(result["online"])
        self.assertTrue(result.get("error"))

    async def test_non_object_configuration_returns_clear_error(self):
        result = await read_tcp_input({
            "id": "tcp-source", "name": "TCP Source",
            "input_config": "[]",
        }, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    async def test_rejects_invalid_field_mapping_shapes(self):
        for mapping in ([], {"artist": ["artist"], "title": "title"}, {"artist": "artist"}):
            reader = FakeReader(b'{"title":"Track"}\\n')
            writer = FakeWriter()
            with patch("app.main.asyncio.open_connection", new=AsyncMock(return_value=(reader, writer))):
                result = await read_tcp_input({
                    "id": "tcp-source", "name": "TCP Source",
                    "input_config": json.dumps({
                        "tcp_host": "127.0.0.1", "tcp_port": 5000,
                        "field_mapping": mapping,
                    }),
                }, record_history=False)
            self.assertFalse(result["online"])
            self.assertIn("field mapping", result["error"].lower())

    async def test_reads_newline_delimited_json_and_maps_metadata(self):
        reader = FakeReader(b'{"now_playing":{"artist":"Example Artist","title":"Example Track"}}\n')
        writer = FakeWriter()
        with patch("app.main.asyncio.open_connection", new=AsyncMock(return_value=(reader, writer))) as connect:
            result = await read_tcp_input({
                "id": "tcp-source", "name": "TCP Source",
                "input_config": json.dumps({
                    "tcp_host": "127.0.0.1", "tcp_port": 5000,
                    "field_mapping": {"artist": "now_playing.artist", "title": "now_playing.title"},
                }),
            }, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Example Artist")
        self.assertEqual(result["title"], "Example Track")
        connect.assert_awaited_once_with("127.0.0.1", 5000, limit=262145)
        self.assertTrue(writer.closed)

    async def test_rejects_tcp_line_over_256_kib(self):
        reader = FakeReader(b'{"title":"' + (b"x" * 262145) + b'"}\\n')
        writer = FakeWriter()
        with patch("app.main.asyncio.open_connection", new=AsyncMock(return_value=(reader, writer))):
            result = await read_tcp_input({
                "id": "tcp-source", "name": "TCP Source",
                "input_config": json.dumps({
                    "tcp_host": "127.0.0.1", "tcp_port": 5000,
                    "field_mapping": {"title": "title"},
                }),
            }, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("exceeds 256 KiB", result["error"])
        self.assertTrue(writer.closed)

    async def test_rejects_non_json_tcp_payload(self):
        reader = FakeReader(b"Artist - Track\n")
        writer = FakeWriter()
        with patch("app.main.asyncio.open_connection", new=AsyncMock(return_value=(reader, writer))):
            result = await read_tcp_input({
                "id": "tcp-source", "name": "TCP Source",
                "input_config": json.dumps({
                    "tcp_host": "127.0.0.1", "tcp_port": 5000,
                    "field_mapping": {"title": "title"},
                }),
            }, record_history=False)
        self.assertFalse(result["online"])
        self.assertTrue(result.get("error"))


if __name__ == "__main__":
    unittest.main()
