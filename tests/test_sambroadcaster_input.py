import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main


SAM_XML = """<?xml version="1.0" encoding="UTF-8"?>
<SAMBroadcaster>
    <title><![CDATA[Allentown]]></title>
    <artist><![CDATA[Billy Joel]]></artist>
    <duration>225</duration>
    <startTime>2026-12-10T14:30:00-06:00</startTime>
    <assetType>S</assetType>
    <playoutId><![CDATA[C:\\Program Files\\SAM\\Songs\\Allentown.mp3]]></playoutId>
</SAMBroadcaster>
"""


class SamBroadcasterInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_json_configuration_returns_offline_error(self):
        source = self.source()
        source["input_config"] = "{invalid"
        result = await main.read_sambroadcaster_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        source = self.source()
        source["input_config"] = "[]"
        result = await main.read_sambroadcaster_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "sam_nowplaying.xml"
        self.path.write_text(SAM_XML, encoding="utf-8")

    def source(self):
        return {
            "id": "sam-main",
            "name": "SAM Broadcaster Main",
            "input_type": "sambroadcaster",
            "station_shortcode": "main_fm",
            "base_url": str(self.path),
            "input_config": json.dumps({"sambroadcaster_path": str(self.path)}),
        }

    def test_duration_supports_seconds_and_clock_formats(self):
        self.assertEqual(main._sam_duration_seconds("225"), 225)
        self.assertEqual(main._sam_duration_seconds("03:45"), 225)
        self.assertEqual(main._sam_duration_seconds("01:03:45"), 3825)
        self.assertIsNone(main._sam_duration_seconds("not-a-duration"))
        self.assertIsNone(main._sam_duration_seconds(""))

    def test_timestamp_normalizes_timezone_and_uses_fallback_for_unknown(self):
        self.assertEqual(
            main._sam_timestamp("2026-12-10T14:30:00-06:00", "fallback"),
            "2026-12-10T20:30:00+00:00",
        )
        self.assertEqual(main._sam_timestamp("not-a-date", "fallback"), "fallback")

    async def test_reads_documented_sam_xml_template_and_records_metadata(self):
        source = self.source()
        with patch("app.main.record_now_playing", return_value=True) as record:
            result = await main.read_sambroadcaster_input(source)
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Allentown")
        self.assertEqual(result["artist"], "Billy Joel")
        self.assertEqual(result["duration"], 225)
        self.assertEqual(result["asset_type"], "S")
        self.assertEqual(result["playout_id"], r"C:\Program Files\SAM\Songs\Allentown.mp3")
        self.assertEqual(result["received_at"], "2026-12-10T20:30:00+00:00")
        record.assert_called_once_with(result, "2026-12-10T20:30:00+00:00")

    async def test_accepts_namespace_and_case_insensitive_root(self):
        self.path.write_text(
            '<sam:SAMBROADCASTER xmlns:sam="urn:example:sam"><sam:title>Track</sam:title><sam:artist>Artist</sam:artist></sam:SAMBROADCASTER>',
            encoding="utf-8",
        )
        result = await main.read_sambroadcaster_input(self.source(), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Track")

    async def test_malformed_input_config_returns_clear_error(self):
        source = self.source()
        source["input_config"] = "{not-json"
        result = await main.read_sambroadcaster_input(source)
        self.assertFalse(result["online"])
        self.assertIn("JSON", result["error"])

    async def test_rejects_file_larger_than_256_kib(self):
        self.path.write_bytes(b"x" * 262145)
        result = await main.read_sambroadcaster_input(self.source())
        self.assertFalse(result["online"])
        self.assertIn("exceeds 256 KiB", result["error"])

    async def test_test_read_does_not_write_song_history(self):
        with patch("app.main.record_now_playing") as record:
            result = await main.read_sambroadcaster_input(self.source(), record_history=False)
        self.assertTrue(result["online"])
        record.assert_not_called()

    async def test_rejects_wrong_root_and_empty_title(self):
        source = self.source()
        self.path.write_text("<NowPlaying><title>Song</title></NowPlaying>", encoding="utf-8")
        result = await main.read_sambroadcaster_input(source)
        self.assertFalse(result["online"])
        self.assertIn("SAMBroadcaster", result["error"])
        self.path.write_text("<SAMBroadcaster><artist>Artist</artist></SAMBroadcaster>", encoding="utf-8")
        result = await main.read_sambroadcaster_input(source)
        self.assertFalse(result["online"])
        self.assertIn("title is empty", result["error"])

    async def test_create_payload_stores_xml_file_path(self):
        item = main.InputCreate(
            name="SAM Broadcaster Main",
            input_type="sambroadcaster",
            sambroadcaster_path=str(self.path),
        )
        payload = main.input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], str(self.path))
        self.assertEqual(config["sambroadcaster_path"], str(self.path))

    def test_create_requires_an_absolute_xml_path(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="SAM Broadcaster", input_type="sambroadcaster")
        with self.assertRaises(Exception):
            main.InputCreate(
                name="SAM Broadcaster",
                input_type="sambroadcaster",
                sambroadcaster_path="relative/nowplaying.xml",
            )


if __name__ == "__main__":
    unittest.main()
