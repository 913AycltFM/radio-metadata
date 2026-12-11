import json
import unittest
from unittest.mock import AsyncMock, patch

from app import main


class RCSNexGenInputTests(unittest.IsolatedAsyncioTestCase):
    def source(self, mapping=None):
        return {
            "id": "rcsnexgen-main",
            "name": "RCS NexGen Main",
            "input_type": "rcsnexgen",
            "station_id": "main_fm",
            "input_config": json.dumps({
                "rcsnexgen_port": 3606,
                "rcsnexgen_mapping": mapping or {
                    "title": "NexGen/Title",
                    "artist": "NexGen/Artist",
                    "duration": "NexGen/LengthSeconds",
                    "asset_type": "NexGen/Category",
                },
            }),
        }

    async def test_tcp_handler_maps_configured_xml_paths_and_dispatches(self):
        xml = (
            b'<NexGen><Title>Example Track</Title><Artist>Example Artist</Artist>'
            b'<LengthSeconds>215</LengthSeconds><Category>Music</Category></NexGen>'
        )
        source = self.source()
        main.latest_stations[:] = [
            item for item in main.latest_stations if item.get("id") != source["id"]
        ]
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            server = await __import__("asyncio").start_server(
                lambda reader, writer: main.handle_rcsnexgen_client(reader, writer, source),
                host="127.0.0.1", port=0,
            )
            port = server.sockets[0].getsockname()[1]
            _, writer = await __import__("asyncio").open_connection("127.0.0.1", port)
            writer.write(xml)
            await writer.drain()
            writer.close()
            await writer.wait_closed()
            await __import__("asyncio").sleep(0.05)
            server.close()
            await server.wait_closed()

        received = next(item for item in main.latest_stations if item.get("id") == source["id"])
        self.assertEqual(received["title"], "Example Track")
        self.assertEqual(received["artist"], "Example Artist")
        self.assertEqual(received["duration"], 215)
        self.assertEqual(received["asset_type"], "Music")
        dispatch.assert_awaited_once()

    async def test_missing_mapped_title_does_not_dispatch(self):
        source = self.source({"title": "Missing/Title", "artist": "Missing/Artist"})
        with patch("app.main.record_now_playing") as record, patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            server = await __import__("asyncio").start_server(
                lambda reader, writer: main.handle_rcsnexgen_client(
                    reader, writer, source
                ),
                host="127.0.0.1", port=0,
            )
            port = server.sockets[0].getsockname()[1]
            _, writer = await __import__("asyncio").open_connection("127.0.0.1", port)
            writer.write(b"<NexGen><Artist>Artist only</Artist></NexGen>")
            await writer.drain()
            writer.close()
            await writer.wait_closed()
            await __import__("asyncio").sleep(0.05)
            server.close()
            await server.wait_closed()
        record.assert_not_called()
        dispatch.assert_not_awaited()

    async def test_handler_rejects_invalid_mapping_configuration(self):
        for config in ([], {"rcsnexgen_mapping": []}, {"rcsnexgen_mapping": {"title": ["Title"]}}):
            source = self.source()
            source["input_config"] = json.dumps(config)
            with self.subTest(config=config), patch("app.main.record_now_playing") as record:
                server = await __import__("asyncio").start_server(
                    lambda reader, writer: main.handle_rcsnexgen_client(reader, writer, source),
                    host="127.0.0.1", port=0,
                )
                port = server.sockets[0].getsockname()[1]
                _, writer = await __import__("asyncio").open_connection("127.0.0.1", port)
                writer.write(b"<NexGen><Title>Track</Title></NexGen>")
                await writer.drain()
                writer.close()
                await writer.wait_closed()
                await __import__("asyncio").sleep(0.05)
                server.close()
                await server.wait_closed()
            record.assert_not_called()

    def test_input_validation_requires_station_and_title_mapping(self):
        with self.assertRaises(ValueError):
            main.InputCreate(
                name="NexGen",
                input_type="rcsnexgen",
                station_id="main_fm",
                rcsnexgen_mapping={"artist": "Artist"},
            )


if __name__ == "__main__":
    unittest.main()
