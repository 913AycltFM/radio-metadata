import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app import main


PAD = {
    "padUpdate": {
        "dateTime": "2026-12-10T14:30:00-06:00",
        "hostName": "rdairplay-1",
        "machine": 1,
        "onairFlag": True,
        "mode": "Automatic",
        "service": {"name": "Main FM", "description": "Main log"},
        "log": {"name": "Weekday"},
        "now": {
            "startDateTime": "2026-12-10T14:30:00-06:00",
            "cartNumber": 10477,
            "cartType": "Audio",
            "cutNumber": 1,
            "length": 225500,
            "groupName": "MUSIC",
            "title": "Allentown",
            "artist": "Beyoncé",
            "album": "The Hits",
            "userDefined": "DJ Example",
        },
        "next": {"title": "Next Song", "artist": "Next Artist"},
    }
}


class RivendellInputTests(unittest.IsolatedAsyncioTestCase):
    def source(self):
        return {
            "id": "rivendell-main",
            "name": "Rivendell Main",
            "input_type": "rivendell",
            "station_id": "main_fm",
            "input_config": json.dumps({
                "rivendell_host": "127.0.0.1",
                "rivendell_port": 34289,
                "rivendell_extended": False,
            }),
        }

    def test_duration_is_converted_from_milliseconds(self):
        self.assertEqual(main._rivendell_duration(225500), 226)
        self.assertEqual(main._rivendell_duration("168700"), 169)
        self.assertIsNone(main._rivendell_duration(-1))
        self.assertIsNone(main._rivendell_duration("invalid"))

    def test_timestamp_is_normalized_to_utc(self):
        self.assertEqual(
            main._rivendell_timestamp("2026-12-10T14:30:00-06:00", "fallback"),
            "2026-12-10T20:30:00+00:00",
        )
        self.assertEqual(main._rivendell_timestamp("not-a-time", "fallback"), "fallback")

    async def test_pad_update_maps_metadata_and_dispatches(self):
        source = self.source()
        main.latest_stations[:] = [item for item in main.latest_stations if item.get("id") != source["id"]]
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            await main.process_rivendell_pad(source, PAD)
        received = next(item for item in main.latest_stations if item["id"] == source["id"])
        self.assertEqual(received["station_id"], "main_fm")
        self.assertEqual(received["title"], "Allentown")
        self.assertEqual(received["artist"], "Beyoncé")
        self.assertEqual(received["album"], "The Hits")
        self.assertEqual(received["duration"], 226)
        self.assertEqual(received["asset_type"], "Audio")
        self.assertEqual(received["next_title"], "Next Song")
        self.assertTrue(received["on_air"])
        self.assertEqual(received["cart_number"], 10477)
        self.assertEqual(received["received_at"], "2026-12-10T20:30:00+00:00")
        dispatch.assert_awaited_once()

    async def test_rejects_missing_pad_update_and_missing_title(self):
        source = self.source()
        with self.assertRaisesRegex(ValueError, "padUpdate"):
            await main.process_rivendell_pad(source, {})
        with self.assertRaisesRegex(ValueError, "title"):
            await main.process_rivendell_pad(source, {"padUpdate": {"now": {}}})

    async def test_persistent_tcp_worker_accepts_split_utf8_and_json(self):
        source = self.source()
        main.latest_stations[:] = [item for item in main.latest_stations if item.get("id") != source["id"]]
        payload = json.dumps(PAD, ensure_ascii=False).encode("utf-8")
        split = payload.index("é".encode("utf-8")) + 1
        accepted = asyncio.Event()

        async def client(reader, writer):
            writer.write(payload[:split])
            await writer.drain()
            await asyncio.sleep(0.02)
            writer.write(payload[split:])
            await writer.drain()
            accepted.set()
            writer.close()
            await writer.wait_closed()

        server = await asyncio.start_server(client, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        source["input_config"] = json.dumps({
            "rivendell_host": "127.0.0.1", "rivendell_port": port, "rivendell_extended": False
        })
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            worker = asyncio.create_task(main._rivendell_feed_worker(source))
            try:
                await asyncio.wait_for(accepted.wait(), timeout=2)
                for _ in range(30):
                    if any(item.get("id") == source["id"] for item in main.latest_stations):
                        break
                    await asyncio.sleep(0.01)
            finally:
                worker.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await worker
                server.close()
                await server.wait_closed()
        received = next(item for item in main.latest_stations if item["id"] == source["id"])
        self.assertEqual(received["artist"], "Beyoncé")
        dispatch.assert_awaited_once()

    async def test_create_input_stores_host_port_and_extended_flag(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            item = main.InputCreate(
                name="Rivendell Main",
                input_type="rivendell",
                station_id="main_fm",
                rivendell_host="rd.example.lan",
                rivendell_extended=True,
            )
            response = await main.create_input(item)
        stored = save.call_args.args[0]
        config = json.loads(stored["input_config"])
        self.assertEqual(response["input"]["input_type"], "rivendell")
        self.assertEqual(stored["base_url"], "tcp://rd.example.lan:34290")
        self.assertEqual(config["rivendell_host"], "rd.example.lan")
        self.assertEqual(config["rivendell_port"], 34290)
        self.assertTrue(config["rivendell_extended"])

    def test_create_requires_host_and_valid_station_id(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="Rivendell", input_type="rivendell", station_id="main_fm")
        with self.assertRaises(Exception):
            main.InputCreate(
                name="Rivendell", input_type="rivendell", station_id="bad station",
                rivendell_host="rd.example.lan",
            )


    async def test_standard_pad_without_next_item_clears_next_title(self):
        source = self.source()
        update = {
            "padUpdate": {
                "dateTime": "invalid",
                "now": {
                    "title": "Current Song",
                    "artist": "Current Artist",
                    "length": 180000,
                },
            }
        }
        with patch("app.main.record_now_playing", return_value=False), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            await main.process_rivendell_pad(source, update)
        received = next(item for item in main.latest_stations if item["id"] == source["id"])
        self.assertEqual(received["title"], "Current Song")
        self.assertEqual(received["artist"], "Current Artist")
        self.assertEqual(received["duration"], 180)
        self.assertEqual(received["next_title"], "")
        self.assertFalse(received["on_air"])
        self.assertIsNotNone(received["received_at"])
        dispatch.assert_not_awaited()


    async def test_accepts_legacy_camel_case_on_air_flag_alias(self):
        source = self.source()
        update = {
            "padUpdate": {
                "onAirFlag": True,
                "now": {"title": "Alias Test", "artist": "Artist"},
            }
        }
        with patch("app.main.record_now_playing", return_value=False), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ):
            await main.process_rivendell_pad(source, update)
        received = next(item for item in main.latest_stations if item["id"] == source["id"])
        self.assertTrue(received["on_air"])

    async def test_processes_consecutive_pad_documents(self):
        source = self.source()
        first = {"padUpdate": {"now": {"title": "First Track", "artist": "A"}}}
        second = {"padUpdate": {"now": {"title": "Second Track", "artist": "B"}}}
        payload = (json.dumps(first) + json.dumps(second)).encode("utf-8")
        accepted = asyncio.Event()

        async def client(reader, writer):
            writer.write(payload)
            await writer.drain()
            accepted.set()
            writer.close()
            await writer.wait_closed()

        server = await asyncio.start_server(client, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        source["input_config"] = json.dumps({
            "rivendell_host": "127.0.0.1", "rivendell_port": port, "rivendell_extended": False
        })
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            worker = asyncio.create_task(main._rivendell_feed_worker(source))
            try:
                await asyncio.wait_for(accepted.wait(), timeout=2)
                for _ in range(40):
                    received = next((item for item in main.latest_stations if item.get("id") == source["id"]), None)
                    if received and received.get("title") == "Second Track":
                        break
                    await asyncio.sleep(0.01)
            finally:
                worker.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await worker
                server.close()
                await server.wait_closed()
        self.assertEqual(received["title"], "Second Track")
        self.assertEqual(dispatch.await_count, 2)


    async def test_rejects_complete_oversized_json_document_before_processing(self):
        source = self.source()
        payload = json.dumps({
            "padUpdate": {"now": {"title": "Oversized", "artist": "Artist"}},
            "padding": "x" * 70000,
        }).encode("utf-8")
        sent = asyncio.Event()

        async def client(reader, writer):
            writer.write(payload)
            await writer.drain()
            sent.set()
            writer.close()
            await writer.wait_closed()

        server = await asyncio.start_server(client, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        source["input_config"] = json.dumps({
            "rivendell_host": "127.0.0.1", "rivendell_port": port, "rivendell_extended": False
        })
        with patch("app.main.process_rivendell_pad", new_callable=AsyncMock) as process:
            worker = asyncio.create_task(main._rivendell_feed_worker(source))
            try:
                await asyncio.wait_for(sent.wait(), timeout=2)
                await asyncio.sleep(0.05)
            finally:
                worker.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await worker
                server.close()
                await server.wait_closed()
        process.assert_not_awaited()



if __name__ == "__main__":
    unittest.main()
