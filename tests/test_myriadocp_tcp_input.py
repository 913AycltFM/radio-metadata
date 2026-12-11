import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app import main


TEMPLATE_XML = """<?xml version="1.0" encoding="utf-8"?>
<MetaRadioNow>
  <Title><![CDATA[Song <Title> & More]]></Title>
  <Artist><![CDATA[The Artist]]></Artist>
  <Duration>245</Duration>
  <StartTimestamp>2026-12-11 08:15:30</StartTimestamp>
  <Type>Song</Type>
  <PlayoutId>123456</PlayoutId>
</MetaRadioNow>"""


class FakeReader:
    def __init__(self, payload: bytes, chunk_size: int = 4096):
        self.payload = payload
        self.chunk_size = chunk_size

    async def read(self, size: int) -> bytes:
        take = min(size, self.chunk_size)
        payload, self.payload = self.payload[:take], self.payload[take:]
        return payload


class FakeWriter:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True

    async def wait_closed(self):
        return None


class MyriadOcpTcpInputTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.source = {
            "id": "myriad-main",
            "name": "Myriad OCP Main",
            "input_type": "myriadocp_tcp",
            "station_id": "main_fm",
            "enabled": True,
            "input_config": json.dumps({"myriadocp_tcp_port": 3604}),
        }
        self.previous_latest = list(main.latest_stations)

    def tearDown(self):
        main.latest_stations[:] = self.previous_latest

    def test_parses_meta_radio_template_fields(self):
        values = main.parse_myriadocp_tcp_xml(TEMPLATE_XML)
        self.assertEqual(values["title"], "Song <Title> & More")
        self.assertEqual(values["artist"], "The Artist")
        self.assertEqual(values["duration"], 245)
        self.assertEqual(values["asset_type"], "Song")
        self.assertEqual(values["record_id"], "123456")
        self.assertEqual(values["start_timestamp"], "2026-12-11 08:15:30")

    def test_duration_supports_seconds_and_time_strings(self):
        self.assertEqual(main._myriadocp_duration("245"), 245)
        self.assertEqual(main._myriadocp_duration("04:05"), 245)
        self.assertEqual(main._myriadocp_duration("00:04:05.500"), 246)
        self.assertIsNone(main._myriadocp_duration("not-a-duration"))
        self.assertIsNone(main._myriadocp_duration("90000"))

    def test_rejects_wrong_root_and_missing_title(self):
        with self.assertRaises(ValueError):
            main.parse_myriadocp_tcp_xml("<NowPlaying><Title>Song</Title></NowPlaying>")
        with self.assertRaises(ValueError):
            main.parse_myriadocp_tcp_xml("<MetaRadioNow><Artist>Artist</Artist></MetaRadioNow>")

    async def test_process_dispatches_metadata_to_destination_station(self):
        with patch("app.main.record_now_playing", return_value=True), patch.object(
            main, "dispatch_metadata", new=AsyncMock()
        ) as dispatch:
            result = await main.process_myriadocp_tcp_xml(self.source, TEMPLATE_XML)
        self.assertTrue(result)
        dispatch.assert_awaited_once()
        metadata = dispatch.await_args.args[0]
        self.assertEqual(metadata["station_id"], "main_fm")
        self.assertEqual(metadata["input_type"], "myriadocp_tcp")
        self.assertEqual(metadata["title"], "Song <Title> & More")
        self.assertEqual(metadata["artist"], "The Artist")
        self.assertEqual(metadata["duration"], 245)
        self.assertEqual(metadata["record_id"], "123456")

    async def test_tcp_handler_accepts_split_xml_chunks_and_closes_connection(self):
        writer = FakeWriter()
        with patch("app.main.record_now_playing", return_value=True), patch.object(
            main, "dispatch_metadata", new=AsyncMock()
        ) as dispatch:
            await main.handle_myriadocp_tcp_client(
                FakeReader(TEMPLATE_XML.encode("utf-8"), chunk_size=17),
                writer,
                self.source,
            )
        self.assertTrue(writer.closed)
        dispatch.assert_awaited_once()

    async def test_tcp_handler_rejects_oversized_xml(self):
        writer = FakeWriter()
        oversized = b"<MetaRadioNow>" + (b" " * 65550)
        with patch("app.main.record_now_playing") as record, patch.object(
            main, "dispatch_metadata", new=AsyncMock()
        ) as dispatch:
            await main.handle_myriadocp_tcp_client(FakeReader(oversized), writer, self.source)
        self.assertTrue(writer.closed)
        record.assert_not_called()
        dispatch.assert_not_awaited()

    async def test_tcp_handler_rejects_malformed_xml(self):
        writer = FakeWriter()
        with patch("app.main.record_now_playing") as record, patch.object(
            main, "dispatch_metadata", new=AsyncMock()
        ) as dispatch:
            await main.handle_myriadocp_tcp_client(
                FakeReader(b"<MetaRadioNow><Title>broken</MetaRadioNow>"),
                writer,
                self.source,
            )
        record.assert_not_called()
        dispatch.assert_not_awaited()

    def test_create_persists_tcp_port_and_station_id(self):
        item = main.InputCreate(
            name="Myriad OCP Main",
            input_type="myriadocp_tcp",
            station_id="main_fm",
            myriadocp_tcp_port=3610,
        )
        payload = main.input_payload(item)
        self.assertEqual(payload["input_type"], "myriadocp_tcp")
        self.assertEqual(payload["station_id"], "main_fm")
        self.assertEqual(payload["base_url"], "tcp://0.0.0.0:3610")
        self.assertEqual(
            json.loads(payload["input_config"])["myriadocp_tcp_port"],
            3610,
        )

    async def test_listener_binds_configured_tcp_port(self):
        class FakeSocket:
            def getsockname(self):
                return ("0.0.0.0", 3610)

        class FakeServer:
            sockets = [FakeSocket()]

            def close(self):
                return None

            async def wait_closed(self):
                return None

        server = FakeServer()
        self.source["input_config"] = json.dumps({"myriadocp_tcp_port": 3610})
        started = {}

        async def fake_start_server(handler, *, host, port, limit):
            started.update({"host": host, "port": port, "limit": limit})
            return server

        try:
            with patch("app.main.list_inputs", return_value=[self.source]), patch(
                "app.main.asyncio.start_server", side_effect=fake_start_server
            ), patch("app.main.asyncio.sleep", side_effect=asyncio.CancelledError):
                with self.assertRaises(asyncio.CancelledError):
                    await main.myriadocp_tcp_listener_loop()
            self.assertEqual(started["port"], 3610)
            self.assertEqual(started["limit"], 65536)
            self.assertIn(self.source["id"], main.myriadocp_tcp_servers)
        finally:
            main.myriadocp_tcp_servers.pop(self.source["id"], None)
            main.myriadocp_tcp_server_configs.pop(self.source["id"], None)

    async def test_read_station_reports_tcp_push_mode(self):
        result = await main.read_station(None, self.source)
        self.assertFalse(result["online"])
        self.assertIn("TCP port 3604", result["error"])


if __name__ == "__main__":
    unittest.main()
