import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app import main


class PlayoutONEProInputTests(unittest.IsolatedAsyncioTestCase):
    def source(self, mapping=None):
        return {
            "id": "playoutone-main",
            "name": "PlayoutONE Pro Main",
            "input_type": "playoutone",
            "station_id": "main_fm",
            "input_config": json.dumps({
                "playoutone_port": 3601,
                "playoutone_mapping": mapping or {
                    "artist": "artist", "title": "title", "album": "album",
                    "duration": "duration", "asset_type": "type",
                    "dj": "dj", "next_title": "next_title",
                },
            }),
        }

    def test_duration_supports_seconds_milliseconds_and_clock_format(self):
        self.assertEqual(main._playoutone_duration("212"), 212)
        self.assertEqual(main._playoutone_duration("212000"), 212)
        self.assertEqual(main._playoutone_duration("00:03:32"), 212)
        self.assertIsNone(main._playoutone_duration("invalid"))

    async def test_tcp_handler_accepts_mapped_xml_and_dispatches_metadata(self):
        xml = b"<nowplaying><artist>Artist Example</artist><title>Song Example</title><album>Album</album><duration>212</duration><type>Music</type><dj>DJ Example</dj><next_title>Next Song</next_title></nowplaying>"
        source = self.source()
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            server = await asyncio.start_server(
                lambda reader, writer: main.handle_playoutone_client(reader, writer, source),
                host="127.0.0.1", port=0,
            )
            port = server.sockets[0].getsockname()[1]
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(xml)
            await writer.drain()
            writer.close()
            await writer.wait_closed()
            await asyncio.sleep(0.05)
            server.close()
            await server.wait_closed()
        received = next(item for item in main.latest_stations if item["id"] == "playoutone-main")
        self.assertEqual(received["artist"], "Artist Example")
        self.assertEqual(received["title"], "Song Example")
        self.assertEqual(received["duration"], 212)
        self.assertEqual(received["dj"], "DJ Example")
        dispatch.assert_awaited_once()

    async def test_handler_rejects_xml_without_mapped_title(self):
        source = self.source()
        with patch("app.main.record_now_playing") as record:
            server = await asyncio.start_server(
                lambda reader, writer: main.handle_playoutone_client(reader, writer, source),
                host="127.0.0.1", port=0,
            )
            port = server.sockets[0].getsockname()[1]
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(b"<nowplaying><artist>Artist Only</artist></nowplaying>")
            await writer.drain()
            writer.close()
            await writer.wait_closed()
            await asyncio.sleep(0.05)
            server.close()
            await server.wait_closed()
        record.assert_not_called()

    async def test_handler_rejects_invalid_mapping_configuration(self):
        for config in ([], {"playoutone_mapping": []}, {"playoutone_mapping": {"artist": ["artist"], "title": "title"}}):
            source = self.source()
            source["input_config"] = json.dumps(config)
            with self.subTest(config=config), patch("app.main.record_now_playing") as record:
                server = await asyncio.start_server(
                    lambda reader, writer: main.handle_playoutone_client(reader, writer, source),
                    host="127.0.0.1", port=0,
                )
                port = server.sockets[0].getsockname()[1]
                _, writer = await asyncio.open_connection("127.0.0.1", port)
                writer.write(b"<nowplaying><title>Track</title></nowplaying>")
                await writer.drain()
                writer.close()
                await writer.wait_closed()
                await asyncio.sleep(0.05)
                server.close()
                await server.wait_closed()
            record.assert_not_called()

    async def test_create_saves_listener_and_mapping_configuration(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            item = main.InputCreate(
                name="PlayoutONE Pro Main",
                input_type="playoutone",
                station_id="main_fm",
                playoutone_port=3602,
                playoutone_mapping={"artist":"Track/Artist","title":"Track/Title"},
            )
            response = await main.create_input(item)
        stored = save.call_args.args[0]
        self.assertEqual(response["input"]["input_type"], "playoutone")
        self.assertEqual(stored["base_url"], "tcp://0.0.0.0:3602")
        config = json.loads(stored["input_config"])
        self.assertEqual(config["playoutone_port"], 3602)
        self.assertEqual(config["playoutone_mapping"]["title"], "Track/Title")


if __name__ == "__main__":
    unittest.main()
