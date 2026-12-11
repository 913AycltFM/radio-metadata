import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app import main


class BsiOpXInputTests(unittest.IsolatedAsyncioTestCase):
    def source(self, mode="tcp", mapping=None, path=""):
        return {
            "id": "bsiopx-main",
            "name": "BSI OpX Main",
            "input_type": "bsiopx",
            "station_id": "main_fm",
            "base_url": path or "tcp://0.0.0.0:3605",
            "input_config": json.dumps({
                "bsiopx_mode": mode,
                "bsiopx_port": 3605,
                "bsiopx_path": path,
                "bsiopx_mapping": mapping or {
                    "artist": "nowplaying/artist", "title": "nowplaying/title",
                    "album": "nowplaying/album", "duration": "nowplaying/duration",
                    "asset_type": "nowplaying/type", "dj": "nowplaying/dj",
                    "next_title": "nowplaying/next_title",
                },
            }),
        }

    def test_create_validates_mode_and_required_title_mapping(self):
        item = main.InputCreate(
            name="BSI OpX", input_type="bsiopx", station_id="main_fm",
            bsiopx_mode="tcp", bsiopx_mapping={"artist":"nowplaying/artist","title":"nowplaying/title"},
        )
        self.assertEqual(item.bsiopx_port, 3605)
        with self.assertRaises(ValueError):
            main.InputCreate(name="BSI OpX", input_type="bsiopx", station_id="main_fm", bsiopx_mapping={"artist":"artist"})
        with self.assertRaises(ValueError):
            main.InputCreate(name="BSI OpX", input_type="bsiopx", station_id="main_fm", bsiopx_mode="file", bsiopx_path="relative.xml")

    async def test_tcp_handler_maps_xml_and_dispatches(self):
        xml = b"<pad><nowplaying><artist>Artist Example</artist><title>Song Example</title><album>Album</album><duration>212000</duration><type>Music</type><dj>DJ Example</dj><next_title>Next Song</next_title></nowplaying></pad>"
        source = self.source()
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            server = await asyncio.start_server(
                lambda reader, writer: main.handle_bsiopx_client(reader, writer, source),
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
        received = next(item for item in main.latest_stations if item["id"] == "bsiopx-main")
        self.assertEqual(received["artist"], "Artist Example")
        self.assertEqual(received["title"], "Song Example")
        self.assertEqual(received["duration"], 212)
        self.assertEqual(received["dj"], "DJ Example")
        dispatch.assert_awaited_once()

    async def test_tcp_handler_rejects_missing_title(self):
        source = self.source()
        with patch("app.main.record_now_playing") as record:
            server = await asyncio.start_server(
                lambda reader, writer: main.handle_bsiopx_client(reader, writer, source),
                host="127.0.0.1", port=0,
            )
            port = server.sockets[0].getsockname()[1]
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(b"<pad><nowplaying><artist>Only Artist</artist></nowplaying></pad>")
            await writer.drain()
            writer.close()
            await writer.wait_closed()
            await asyncio.sleep(0.05)
            server.close()
            await server.wait_closed()
        record.assert_not_called()

    async def test_file_reader_maps_xml(self):
        xml = "<pad><nowplaying><artist>File Artist</artist><title>File Track</title><duration>00:03:32</duration></nowplaying></pad>"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "opx.xml"
            path.write_text(xml, encoding="utf-8")
            source = self.source("file", {"artist":"nowplaying/artist","title":"nowplaying/title","duration":"nowplaying/duration"}, str(path))
            with patch("app.main.record_now_playing", return_value=True):
                result = await main.read_bsiopx_file_input(source)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "File Artist")
        self.assertEqual(result["title"], "File Track")
        self.assertEqual(result["duration"], 212)

    async def test_input_payload_persists_bsiopx_configuration(self):
        item = main.InputCreate(
            name="BSI OpX", input_type="bsiopx", station_id="main_fm",
            bsiopx_mode="tcp", bsiopx_port=3607,
            bsiopx_mapping={"artist":"Track/Artist","title":"Track/Title"},
        )
        payload = main.input_payload(item)
        self.assertEqual(payload["base_url"], "tcp://0.0.0.0:3607")
        config = json.loads(payload["input_config"])
        self.assertEqual(config["bsiopx_port"], 3607)
        self.assertEqual(config["bsiopx_mapping"]["title"], "Track/Title")


if __name__ == "__main__":
    unittest.main()
