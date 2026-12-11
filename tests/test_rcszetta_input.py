import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app import main


ZETTA_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<ZettaLite Version="0.0.0">
  <LogEventCollection>
    <LogEvent Type="SONG" Status="READY" Duration="03:05">
      <Asset Type="SONG" Title="Next Song" Artist1="Next Artist" TotalLength="185" />
    </LogEvent>
    <LogEvent Type="SONG" Status="CURRENT" StartTime="2026-12-10T20:00:00Z" Duration="02:40">
      <Asset Type="SONG" AssetTypeName="Song" Title="Current Song"
        Artist1="Artist One" Artist2="Artist Two" Album1="Album One"
        TotalLength="160" />
    </LogEvent>
  </LogEventCollection>
</ZettaLite>
"""


class RCSZettaInputTests(unittest.IsolatedAsyncioTestCase):
    def source(self):
        return {
            "id": "rcszetta-main",
            "name": "RCS Zetta Main",
            "input_type": "rcszetta",
            "station_id": "main_fm",
            "input_config": json.dumps({"rcszetta_port": 3602}),
        }

    def test_duration_supports_seconds_and_mm_ss(self):
        self.assertEqual(main._zetta_duration("160"), 160)
        self.assertEqual(main._zetta_duration("02:40"), 160)
        self.assertIsNone(main._zetta_duration("02:99"))

    def test_current_event_is_selected_not_next_ready_event(self):
        import xml.etree.ElementTree as ET
        event = main._zetta_current_event(ET.fromstring(ZETTA_XML))
        self.assertEqual(event.get("Status"), "CURRENT")

    async def test_tcp_listener_parses_zetta_lite_and_dispatches(self):
        source = self.source()
        main.latest_stations[:] = [item for item in main.latest_stations if item.get("id") != source["id"]]
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            server = await asyncio.start_server(
                lambda reader, writer: main.handle_rcszetta_client(reader, writer, source),
                host="127.0.0.1", port=0,
            )
            port = server.sockets[0].getsockname()[1]
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(ZETTA_XML)
            await writer.drain()
            writer.close()
            await writer.wait_closed()
            await asyncio.sleep(0.05)
            server.close()
            await server.wait_closed()
        received = next(item for item in main.latest_stations if item["id"] == source["id"])
        self.assertEqual(received["station_id"], "main_fm")
        self.assertEqual(received["title"], "Current Song")
        self.assertEqual(received["artist"], "Artist One & Artist Two")
        self.assertEqual(received["album"], "Album One")
        self.assertEqual(received["duration"], 160)
        self.assertEqual(received["asset_type"], "Song")
        self.assertEqual(received["received_at"], "2026-12-10T20:00:00+00:00")
        dispatch.assert_awaited_once()

    async def test_tcp_listener_rejects_payload_without_current_event(self):
        source = self.source()
        with patch("app.main.record_now_playing") as record:
            server = await asyncio.start_server(
                lambda reader, writer: main.handle_rcszetta_client(reader, writer, source),
                host="127.0.0.1", port=0,
            )
            port = server.sockets[0].getsockname()[1]
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(b'<ZettaLite><LogEvent Status="READY"><Asset Title="Not Current"/></LogEvent></ZettaLite>')
            await writer.drain()
            writer.close()
            await writer.wait_closed()
            await asyncio.sleep(0.05)
            server.close()
            await server.wait_closed()
        record.assert_not_called()

    async def test_create_saves_station_and_tcp_listener_port(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            item = main.InputCreate(
                name="RCS Zetta Main",
                input_type="rcszetta",
                station_id="main_fm",
                rcszetta_port=3610,
            )
            response = await main.create_input(item)
        stored = save.call_args.args[0]
        self.assertEqual(response["input"]["input_type"], "rcszetta")
        self.assertEqual(stored["base_url"], "tcp://0.0.0.0:3610")
        self.assertEqual(json.loads(stored["input_config"])["rcszetta_port"], 3610)

    def test_create_requires_valid_station_id(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="RCS Zetta", input_type="rcszetta", station_id="invalid station")


if __name__ == "__main__":
    unittest.main()
