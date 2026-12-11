import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app import main


NOW_PLAYING = b"""<nowplaying>
  <sched_time>56904606</sched_time>
  <air_time>57128000</air_time>
  <stack_pos></stack_pos>
  <title>We Belong</title>
  <artist>Pat Benatar</artist>
  <trivia></trivia>
  <category>MUS</category>
  <cart>1234</cart>
  <intro>5</intro>
  <end></end>
  <station>WABC</station>
  <duration>160143</duration>
  <media_type>SONG</media_type>
  <milliseconds_left></milliseconds_left>
</nowplaying>"""


class WideOrbitInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_json_configuration_returns_offline_error(self):
        source = self.source(input_config="{invalid")
        result = await main.read_wideorbit_file_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        source = self.source(input_config="[]")
        result = await main.read_wideorbit_file_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    def source(self, **overrides):
        item = {
            "id": "wideorbit-main",
            "name": "WideOrbit Main",
            "input_type": "wideorbit",
            "station_id": "main_fm",
            "enabled": True,
            "input_config": json.dumps({
                "wideorbit_mode": "file",
                "wideorbit_nowplaying_path": "/tmp/nowplaying.xml",
                "wideorbit_upcoming_path": "",
            }),
        }
        item.update(overrides)
        return item

    def test_file_configuration_requires_absolute_nowplaying_path(self):
        with self.assertRaises(Exception):
            main.InputCreate(
                name="WideOrbit", input_type="wideorbit",
                station_id="main_fm", wideorbit_nowplaying_path="nowplaying.xml",
            )

    def test_tcp_configuration_requires_distinct_ports(self):
        with self.assertRaises(Exception):
            main.InputCreate(
                name="WideOrbit", input_type="wideorbit", station_id="main_fm",
                wideorbit_mode="tcp", wideorbit_nowplaying_port=12345,
                wideorbit_upcoming_port=12345,
            )
        item = main.InputCreate(
            name="WideOrbit", input_type="wideorbit", station_id="main_fm",
            wideorbit_mode="tcp", wideorbit_nowplaying_port=12345,
            wideorbit_upcoming_port=12346,
        )
        payload = main.input_payload(item)
        self.assertEqual(payload["base_url"], "tcp://0.0.0.0:12345")
        config = json.loads(payload["input_config"])
        self.assertEqual(config["wideorbit_mode"], "tcp")
        self.assertEqual(config["wideorbit_upcoming_port"], 12346)

    def test_parses_documented_nowplaying_xml_and_milliseconds(self):
        parsed = main.parse_wideorbit_xml(NOW_PLAYING)
        self.assertEqual(parsed["title"], "We Belong")
        self.assertEqual(parsed["artist"], "Pat Benatar")
        self.assertEqual(parsed["duration"], 160)
        self.assertEqual(parsed["asset_type"], "SONG")
        self.assertEqual(parsed["category"], "MUS")
        self.assertEqual(parsed["cart"], "1234")

    def test_duration_accepts_integer_milliseconds_and_rounds_to_seconds(self):
        self.assertEqual(main._wideorbit_duration("160143"), 160)
        self.assertEqual(main._wideorbit_duration("160500"), 161)
        self.assertEqual(main._wideorbit_duration("0"), 0)

    def test_duration_rejects_fractional_negative_and_out_of_range_values(self):
        for value in ("1.5", "-1000", "86400001", "1e3", "NaN", "inf"):
            with self.subTest(value=value):
                self.assertIsNone(main._wideorbit_duration(value))

    def test_bounded_file_reader_stops_at_limit_plus_one(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.xml"
            path.write_bytes(b"x" * 65537)
            with self.assertRaisesRegex(ValueError, "exceeds 64 KiB"):
                main._read_wideorbit_xml_file(str(path), "Now Playing")
            path.write_bytes(b"x" * 65536)
            self.assertEqual(len(main._read_wideorbit_xml_file(str(path), "Now Playing")), 65536)

    def test_rejects_wrong_root_and_missing_title(self):
        with self.assertRaises(ValueError):
            main.parse_wideorbit_xml(b"<playlist><title>Song</title></playlist>")
        with self.assertRaises(ValueError):
            main.parse_wideorbit_xml(b"<nowplaying><artist>Artist</artist></nowplaying>")

    async def test_records_and_dispatches_nowplaying(self):
        main.latest_stations.clear()
        with patch("app.main.record_now_playing", return_value=True) as record, \
             patch("app.main.dispatch_metadata", new_callable=AsyncMock) as dispatch:
            accepted = await main.process_wideorbit_xml(self.source(), NOW_PLAYING)
        self.assertTrue(accepted)
        metadata = record.call_args.args[0]
        self.assertEqual(metadata["station_id"], "main_fm")
        self.assertEqual(metadata["artist"], "Pat Benatar")
        self.assertEqual(metadata["title"], "We Belong")
        self.assertEqual(metadata["duration"], 160)
        dispatch.assert_awaited_once()

    async def test_stack_change_updates_next_title_without_new_history(self):
        main.latest_stations[:] = [{
            "id": "wideorbit-main", "station_id": "main_fm",
            "artist": "Pat Benatar", "title": "We Belong", "next_title": "",
        }]
        upcoming = b"<nowplaying><title>Love Is a Battlefield</title><artist>Pat Benatar</artist></nowplaying>"
        with patch("app.main.record_now_playing") as record, \
             patch("app.main.dispatch_metadata", new_callable=AsyncMock) as dispatch:
            accepted = await main.process_wideorbit_xml(self.source(), upcoming, "upcoming")
        self.assertTrue(accepted)
        self.assertEqual(main.latest_stations[0]["next_title"], "Love Is a Battlefield")
        record.assert_not_called()
        dispatch.assert_awaited_once()

    async def test_file_stackchange_change_triggers_dispatch_without_new_history(self):
        with tempfile.TemporaryDirectory() as directory:
            now_path = Path(directory) / "wo_startplay.xml"
            next_path = Path(directory) / "wo_stackchange.xml"
            now_path.write_bytes(NOW_PLAYING)
            next_path.write_bytes(b"<nowplaying><title>New Upcoming Song</title></nowplaying>")
            source = self.source(input_config=json.dumps({
                "wideorbit_mode": "file",
                "wideorbit_nowplaying_path": str(now_path),
                "wideorbit_upcoming_path": str(next_path),
            }))
            main.latest_stations[:] = [{
                "id": "wideorbit-main", "title": "We Belong",
                "artist": "Pat Benatar", "next_title": "Old Upcoming Song",
            }]
            with patch("app.main.record_now_playing", return_value=False):
                result = await main.read_wideorbit_file_input(source)
        self.assertTrue(result["online"])
        self.assertTrue(result["metadata_changed"])
        self.assertEqual(result["next_title"], "New Upcoming Song")

    async def test_tcp_handler_accepts_split_xml_document(self):
        import asyncio

        class FakeWriter:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

            async def wait_closed(self):
                return None

        reader = asyncio.StreamReader()
        reader.feed_data(NOW_PLAYING[:75])
        reader.feed_data(NOW_PLAYING[75:])
        reader.feed_eof()
        writer = FakeWriter()
        with patch("app.main.process_wideorbit_xml", new_callable=AsyncMock) as process:
            await main.handle_wideorbit_client(reader, writer, self.source(), "nowplaying")
        process.assert_awaited_once()
        self.assertTrue(writer.closed)
        self.assertEqual(process.await_args.args[1], NOW_PLAYING)

    async def test_reads_nowplaying_and_optional_stackchange_files(self):
        with tempfile.TemporaryDirectory() as directory:
            now_path = Path(directory) / "wo_startplay.xml"
            next_path = Path(directory) / "wo_stackchange.xml"
            now_path.write_bytes(NOW_PLAYING)
            next_path.write_bytes(b"<nowplaying><title>Love Is a Battlefield</title></nowplaying>")
            source = self.source(input_config=json.dumps({
                "wideorbit_mode": "file",
                "wideorbit_nowplaying_path": str(now_path),
                "wideorbit_upcoming_path": str(next_path),
            }))
            with patch("app.main.record_now_playing", return_value=True):
                result = await main.read_wideorbit_file_input(source)
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "We Belong")
        self.assertEqual(result["next_title"], "Love Is a Battlefield")
        self.assertEqual(result["station_id"], "main_fm")


if __name__ == "__main__":
    unittest.main()
