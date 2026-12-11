import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main


SIMIAN_XML = """<?xml version="1.0" encoding="UTF-8"?>
<MetaNow>
  <Type><![CDATA[SONG]]></Type>
  <StartTimestamp><![CDATA[12/10/2026 02:30:00 PM]]></StartTimestamp>
  <Duration><![CDATA[03:45]]></Duration>
  <Title><![CDATA[Allentown]]></Title>
  <Artist><![CDATA[Billy Joel]]></Artist>
  <Album><![CDATA[The Nylon Curtain]]></Album>
  <Filename><![CDATA[C:\\Music\\Billy Joel\\Allentown.mp3]]></Filename>
</MetaNow>
"""


class SimianInputTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "SimianData.xml"
        self.path.write_text(SIMIAN_XML, encoding="utf-8")

    def source(self):
        return {
            "id": "simian-main",
            "name": "Simian Main",
            "input_type": "simian",
            "station_id": "main_fm",
            "base_url": str(self.path),
            "input_config": json.dumps({"simian_path": str(self.path)}),
        }

    def test_duration_accepts_mm_ss_and_hh_mm_ss(self):
        self.assertEqual(main._simian_duration("03:45"), 225)
        self.assertEqual(main._simian_duration("01:03:45"), 3825)
        self.assertEqual(main._simian_duration("225"), 225)
        self.assertIsNone(main._simian_duration("03:99"))

    async def test_reads_simian_metanow_xml_and_maps_metadata(self):
        with patch("app.main.record_now_playing", return_value=True) as record:
            result = await main.read_simian_input(self.source())
        self.assertTrue(result["online"])
        self.assertEqual(result["station_id"], "main_fm")
        self.assertEqual(result["title"], "Allentown")
        self.assertEqual(result["artist"], "Billy Joel")
        self.assertEqual(result["album"], "The Nylon Curtain")
        self.assertEqual(result["duration"], 225)
        self.assertEqual(result["asset_type"], "SONG")
        self.assertEqual(result["filename"], r"C:\Music\Billy Joel\Allentown.mp3")
        self.assertEqual(result["played_at_text"], "12/10/2026 02:30:00 PM")
        record.assert_called_once()

    async def test_accepts_namespaced_metanow_xml(self):
        self.path.write_text(
            '<s:MetaNow xmlns:s="urn:simian"><s:Title>Song</s:Title>'
            '<s:Artist>Artist</s:Artist></s:MetaNow>',
            encoding="utf-8",
        )
        result = await main.read_simian_input(self.source(), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Song")

    async def test_rejects_wrong_root_and_empty_title(self):
        self.path.write_text("<NowPlaying><Title>Song</Title></NowPlaying>", encoding="utf-8")
        result = await main.read_simian_input(self.source())
        self.assertFalse(result["online"])
        self.assertIn("MetaNow", result["error"])
        self.path.write_text("<MetaNow><Artist>Artist</Artist></MetaNow>", encoding="utf-8")
        result = await main.read_simian_input(self.source())
        self.assertFalse(result["online"])
        self.assertIn("Title is empty", result["error"])

    async def test_rejects_malformed_input_config_without_raising(self):
        source = self.source()
        source["input_config"] = "{invalid"
        result = await main.read_simian_input(source)
        self.assertFalse(result["online"])
        self.assertIn("configuration is invalid JSON", result["error"])

    async def test_rejects_non_object_input_config(self):
        source = self.source()
        source["input_config"] = "[]"
        result = await main.read_simian_input(source)
        self.assertFalse(result["online"])
        self.assertIn("must be a JSON object", result["error"])

    async def test_does_not_record_history_for_oversized_file(self):
        self.path.write_text("<MetaNow>" + (" " * 262145) + "</MetaNow>", encoding="utf-8")
        with patch("app.main.record_now_playing") as record:
            result = await main.read_simian_input(self.source())
        self.assertFalse(result["online"])
        record.assert_not_called()

    async def test_rejects_oversized_xml(self):
        self.path.write_text("<MetaNow>" + (" " * 262145) + "</MetaNow>", encoding="utf-8")
        result = await main.read_simian_input(self.source())
        self.assertFalse(result["online"])
        self.assertIn("256 KiB", result["error"])

    def test_create_requires_absolute_path_and_station_id(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="Simian", input_type="simian", station_id="main_fm")
        with self.assertRaises(Exception):
            main.InputCreate(name="Simian", input_type="simian", station_id="main_fm", simian_path="relative.xml")
        item = main.InputCreate(
            name="Simian Main", input_type="simian",
            station_id="main_fm", simian_path=str(self.path),
        )
        self.assertEqual(item.simian_path, str(self.path))


if __name__ == "__main__":
    unittest.main()
