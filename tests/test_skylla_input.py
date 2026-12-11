import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app import main


class SkyllaInputTests(unittest.IsolatedAsyncioTestCase):
    def source(self, mapping=None):
        return {
            "id": "skylla-main",
            "name": "Skylla Main",
            "input_type": "skylla",
            "station_id": "main_fm",
            "input_config": json.dumps({
                "skylla_port": 3605,
                "skylla_mapping": mapping or {
                    "artist": "NowPlaying/Artist",
                    "title": "NowPlaying/Title",
                    "album": "NowPlaying/Album",
                    "duration": "NowPlaying/Duration",
                    "asset_type": "NowPlaying/AssetType",
                },
            }),
        }

    async def test_tcp_handler_accepts_configured_xml_paths_and_dispatches(self):
        xml = (
            b"<NowPlaying><Artist>Artist Example</Artist><Title>Song Example</Title>"
            b"<Album>Album Example</Album><Duration>00:03:32</Duration>"
            b"<AssetType>M</AssetType></NowPlaying>"
        )
        source = self.source({
            "artist": "NowPlaying/Artist",
            "title": "NowPlaying/Title",
            "album": "NowPlaying/Album",
            "duration": "NowPlaying/Duration",
            "asset_type": "NowPlaying/AssetType",
        })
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
        received = next(item for item in main.latest_stations if item["id"] == "skylla-main")
        self.assertEqual(received["input_type"], "skylla")
        self.assertEqual(received["station_id"], "main_fm")
        self.assertEqual(received["artist"], "Artist Example")
        self.assertEqual(received["title"], "Song Example")
        self.assertEqual(received["album"], "Album Example")
        self.assertEqual(received["duration"], 212)
        self.assertEqual(received["asset_type"], "M")
        dispatch.assert_awaited_once()

    async def test_handler_rejects_xml_without_configured_title(self):
        source = self.source({"artist": "NowPlaying/Artist", "title": "NowPlaying/Title"})
        with patch("app.main.record_now_playing") as record:
            server = await asyncio.start_server(
                lambda reader, writer: main.handle_playoutone_client(reader, writer, source),
                host="127.0.0.1", port=0,
            )
            port = server.sockets[0].getsockname()[1]
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(b"<NowPlaying><Artist>Artist Only</Artist></NowPlaying>")
            await writer.drain()
            writer.close()
            await writer.wait_closed()
            await asyncio.sleep(0.05)
            server.close()
            await server.wait_closed()
        record.assert_not_called()

    async def test_create_requires_station_and_xml_title_mapping(self):
        with self.assertRaises(ValueError):
            main.InputCreate(name="Skylla", input_type="skylla", station_id="main_fm")
        with self.assertRaises(ValueError):
            main.InputCreate(
                name="Skylla", input_type="skylla", station_id="main_fm",
                skylla_mapping={"artist": "NowPlaying/Artist", "title": ""},
            )

    async def test_create_persists_tcp_port_and_mapping(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            item = main.InputCreate(
                name="Skylla Main",
                input_type="skylla",
                station_id="main_fm",
                skylla_port=3607,
                skylla_mapping={"artist": "NowPlaying/Artist", "title": "NowPlaying/Title"},
            )
            response = await main.create_input(item)
        stored = save.call_args.args[0]
        self.assertEqual(response["input"]["input_type"], "skylla")
        self.assertEqual(stored["base_url"], "tcp://0.0.0.0:3607")
        config = json.loads(stored["input_config"])
        self.assertEqual(config["skylla_port"], 3607)
        self.assertEqual(config["skylla_mapping"]["title"], "NowPlaying/Title")


if __name__ == "__main__":
    unittest.main()
