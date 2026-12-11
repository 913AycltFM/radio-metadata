import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app import main


SS32_XML = """<?xml version="1.0" encoding="UTF-8"?>
<NowPlaying>
  <Call>GGLA-FM</Call>
  <Events>
    <SS32Event pos="0" valid="true">
      <CatId>110</CatId><CutId>9054</CutId><Type>SONG</Type>
      <SecondsRemaining> </SecondsRemaining>
      <Title><![CDATA[Once Bitten, Twice Shy ]]></Title>
      <Artist><![CDATA[Great White ]]></Artist>
      <Intro>21</Intro><Len>04:59</Len>
      <Raw><![CDATA[1109054SONG Once Bitten, Twice Shy Great White P21F04:59]]></Raw>
    </SS32Event>
    <SS32Event pos="1" valid="true">
      <CatId>103</CatId><CutId>1058</CutId><Type>NONT</Type>
      <Title><![CDATA[Hello It's Me ]]></Title>
      <Artist><![CDATA[Todd Rundgren ]]></Artist>
      <Intro>12</Intro><Len>03:38</Len>
    </SS32Event>
  </Events>
</NowPlaying>
"""


class ScottStudioInputTests(unittest.IsolatedAsyncioTestCase):
    def source(self):
        return {
            "id": "ss32-main",
            "name": "Scott Studio Main",
            "input_type": "scottstudio",
            "station_id": "main_fm",
            "input_config": json.dumps({"scottstudio_port": 5005}),
        }

    def test_duration_parses_mm_ss_and_rejects_invalid_seconds(self):
        self.assertEqual(main._scottstudio_duration("04:59"), 299)
        self.assertEqual(main._scottstudio_duration("00:00"), 0)
        self.assertIsNone(main._scottstudio_duration("04:99"))
        self.assertIsNone(main._scottstudio_duration(""))

    async def test_documented_nowplaying_xml_maps_first_valid_current_event(self):
        source = self.source()
        with patch("app.main.record_now_playing", return_value=True) as record, patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            await main.process_scottstudio_xml(source, SS32_XML)
        received = next(item for item in main.latest_stations if item["id"] == source["id"])
        self.assertEqual(received["station_id"], "main_fm")
        self.assertEqual(received["title"], "Once Bitten, Twice Shy")
        self.assertEqual(received["artist"], "Great White")
        self.assertEqual(received["duration"], 299)
        self.assertEqual(received["asset_type"], "SONG")
        self.assertEqual(received["category_id"], "110")
        self.assertEqual(received["cart_id"], "9054")
        self.assertEqual(received["intro"], "21")
        record.assert_called_once()
        dispatch.assert_awaited_once()

    async def test_ignores_invalid_events_and_selects_first_valid_event(self):
        source = self.source()
        xml = """<NowPlaying><Events>
        <SS32Event pos="0" valid="false"><Title>Not On Air</Title></SS32Event>
        <SS32Event pos="1" valid="true"><Title>Current Track</Title><Artist>Artist</Artist></SS32Event>
        </Events></NowPlaying>"""
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ):
            await main.process_scottstudio_xml(source, xml)
        received = next(item for item in main.latest_stations if item["id"] == source["id"])
        self.assertEqual(received["title"], "Current Track")
        self.assertEqual(received["artist"], "Artist")

    async def test_rejects_feed_when_all_ss32_events_are_invalid(self):
        source = self.source()
        xml = """<NowPlaying><Events>
        <SS32Event pos="0" valid="false"><Title>Stale Track</Title><Artist>Old Artist</Artist></SS32Event>
        <SS32Event pos="1" valid="false"><Title>Queued Track</Title><Artist>Next Artist</Artist></SS32Event>
        </Events></NowPlaying>"""
        with patch("app.main.record_now_playing") as record, patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            with self.assertRaisesRegex(ValueError, "no valid SS32Event"):
                await main.process_scottstudio_xml(source, xml)
        record.assert_not_called()
        dispatch.assert_not_awaited()

    async def test_valid_flag_whitespace_is_accepted(self):
        source = self.source()
        xml = """<NowPlaying><Events>
        <SS32Event pos="0" valid=" false "><Title>Invalid</Title></SS32Event>
        <SS32Event pos="1" valid=" true "><Title>Current Track</Title><Artist>Artist</Artist></SS32Event>
        </Events></NowPlaying>"""
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ):
            await main.process_scottstudio_xml(source, xml)
        received = next(item for item in main.latest_stations if item["id"] == source["id"])
        self.assertEqual(received["title"], "Current Track")

    async def test_rejects_wrong_root_missing_events_and_empty_current_title(self):
        source = self.source()
        with self.assertRaisesRegex(ValueError, "NowPlaying"):
            await main.process_scottstudio_xml(source, "<Other/>")
        with self.assertRaisesRegex(ValueError, "SS32Event"):
            await main.process_scottstudio_xml(source, "<NowPlaying><Events/></NowPlaying>")
        with self.assertRaisesRegex(ValueError, "title is empty"):
            await main.process_scottstudio_xml(source, "<NowPlaying><SS32Event pos='0'><Artist>A</Artist></SS32Event></NowPlaying>")

    async def test_tcp_listener_accepts_xml_split_across_chunks(self):
        source = self.source()
        accepted = asyncio.Event()

        async def client_handler(reader, writer):
            await main.handle_scottstudio_client(reader, writer, source)
            accepted.set()

        server = await asyncio.start_server(client_handler, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            try:
                _, writer = await asyncio.open_connection("127.0.0.1", port)
                payload = SS32_XML.encode("utf-8")
                split = payload.index(b"Great White") + 4
                writer.write(payload[:split])
                await writer.drain()
                await asyncio.sleep(0.02)
                writer.write(payload[split:])
                await writer.drain()
                writer.close()
                await writer.wait_closed()
                await asyncio.wait_for(accepted.wait(), timeout=2)
            finally:
                server.close()
                await server.wait_closed()
        received = next(item for item in main.latest_stations if item["id"] == source["id"])
        self.assertEqual(received["title"], "Once Bitten, Twice Shy")
        dispatch.assert_awaited_once()

    async def test_tcp_listener_processes_multiple_xml_documents_on_one_connection(self):
        source = self.source()
        second = SS32_XML.replace("Once Bitten, Twice Shy", "Second Track").replace("Great White", "Second Artist")
        accepted = asyncio.Event()

        async def client_handler(reader, writer):
            await main.handle_scottstudio_client(reader, writer, source)
            accepted.set()

        server = await asyncio.start_server(client_handler, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            try:
                _, writer = await asyncio.open_connection("127.0.0.1", port)
                writer.write(SS32_XML.encode("utf-8") + second.encode("utf-8"))
                await writer.drain()
                writer.close()
                await writer.wait_closed()
                await asyncio.wait_for(accepted.wait(), timeout=2)
            finally:
                server.close()
                await server.wait_closed()
        received = next(item for item in main.latest_stations if item["id"] == source["id"])
        self.assertEqual(received["title"], "Second Track")
        self.assertEqual(received["artist"], "Second Artist")
        self.assertEqual(dispatch.await_count, 2)

    async def test_create_input_stores_port_and_station(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            item = main.InputCreate(
                name="Scott Studio Main", input_type="scottstudio",
                station_id="main_fm", scottstudio_port=5010,
            )
            response = await main.create_input(item)
        stored = save.call_args.args[0]
        config = json.loads(stored["input_config"])
        self.assertEqual(response["input"]["input_type"], "scottstudio")
        self.assertEqual(stored["base_url"], "tcp://0.0.0.0:5010")
        self.assertEqual(config["scottstudio_port"], 5010)
        self.assertEqual(stored["station_id"], "main_fm")

    def test_create_requires_valid_station_id_and_port_range(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="Scott Studio", input_type="scottstudio")
        with self.assertRaises(Exception):
            main.InputCreate(name="Scott Studio", input_type="scottstudio", station_id="bad station")
        with self.assertRaises(Exception):
            main.InputCreate(name="Scott Studio", input_type="scottstudio", station_id="main_fm", scottstudio_port=80)


if __name__ == "__main__":
    unittest.main()
