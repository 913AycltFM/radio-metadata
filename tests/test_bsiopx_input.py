import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main


class BsiOpXInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_json_configuration_returns_offline_error(self):
        source = json.loads('{"id":"bsiopx-main","name":"BSI OpX Main","input_type":"bsiopx","station_id":"main_fm","base_url":"/tmp/unused"}')
        source["input_config"] = "{invalid"
        result = await main.read_bsiopx_file_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        source = json.loads('{"id":"bsiopx-main","name":"BSI OpX Main","input_type":"bsiopx","station_id":"main_fm","base_url":"/tmp/unused"}')
        source["input_config"] = "[]"
        result = await main.read_bsiopx_file_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    async def test_rejects_invalid_field_mapping_shapes(self):
        for mapping in (["not-a-mapping"], {"artist": ["artist"], "title": "title"}, {"artist": "artist"}):
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "nowplaying.xml"
                path.write_text("<NowPlaying><artist>Artist</artist><title>Track</title></NowPlaying>")
                result = await main.read_bsiopx_file_input(self.source(str(path), mapping), record_history=False)
            self.assertFalse(result["online"])
            self.assertIn("field mapping", result["error"].lower())

    def source(self, path, mapping=None):
        return {
            "id": "bsiopx-main",
            "name": "BSI OpX Main",
            "input_type": "bsiopx",
            "station_id": "main_fm",
            "base_url": path,
            "input_config": json.dumps({
                "bsiopx_path": path,
                "bsiopx_mapping": mapping or {
                    "artist": "ARTIST", "title": "TITLE",
                    "album": "ALBUM", "duration": "LENGTH",
                },
            }),
        }

    def test_create_requires_absolute_xml_path_and_title_mapping(self):
        item = main.InputCreate(
            name="BSI OpX", input_type="bsiopx", station_id="main_fm",
            bsiopx_path="/mnt/opx/nowplaying.xml",
            bsiopx_mapping={"artist":"ARTIST","title":"TITLE"},
        )
        with self.assertRaises(ValueError):
            main.InputCreate(name="BSI OpX", input_type="bsiopx", station_id="main_fm", bsiopx_path="relative.xml")
        with self.assertRaises(ValueError):
            main.InputCreate(name="BSI OpX", input_type="bsiopx", station_id="main_fm", bsiopx_path="/mnt/opx/nowplaying.xml", bsiopx_mapping={"artist":"ARTIST"})

    async def test_file_reader_maps_opx_xml_and_dispatches_history(self):
        xml = "<PAD><ARTIST>Artist Example</ARTIST><TITLE>Song Example</TITLE><ALBUM>Album</ALBUM><LENGTH>212</LENGTH></PAD>"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "opx.xml"
            path.write_text(xml, encoding="utf-8")
            source = self.source(str(path))
            with patch("app.main.record_now_playing", return_value=True) as record:
                result = await main.read_bsiopx_file_input(source)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Artist Example")
        self.assertEqual(result["title"], "Song Example")
        self.assertEqual(result["album"], "Album")
        self.assertEqual(result["duration"], 212)
        record.assert_called_once()

    async def test_file_reader_rejects_oversized_xml_without_reading_unbounded_content(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "opx.xml"
            path.write_bytes(b"<PAD>" + (b"x" * 65540) + b"</PAD>")
            source = self.source(str(path))
            result = await main.read_bsiopx_file_input(source)
        self.assertFalse(result["online"])
        self.assertIn("exceeds 64 KiB", result["error"])

    async def test_file_reader_reports_missing_mapped_title(self):
        xml = "<PAD><ARTIST>Only Artist</ARTIST></PAD>"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "opx.xml"
            path.write_text(xml, encoding="utf-8")
            source = self.source(str(path))
            with patch("app.main.record_now_playing") as record:
                result = await main.read_bsiopx_file_input(source)
        self.assertFalse(result["online"])
        self.assertIn("title element is empty or missing", result["error"])
        record.assert_not_called()

    def test_input_payload_persists_file_path_and_mapping(self):
        item = main.InputCreate(
            name="BSI OpX", input_type="bsiopx", station_id="main_fm",
            bsiopx_path="/mnt/opx/nowplaying.xml",
            bsiopx_mapping={"artist":"Current/Artist","title":"Current/Title"},
        )
        payload = main.input_payload(item)
        self.assertEqual(payload["base_url"], "/mnt/opx/nowplaying.xml")
        config = json.loads(payload["input_config"])
        self.assertEqual(config["bsiopx_path"], "/mnt/opx/nowplaying.xml")
        self.assertEqual(config["bsiopx_mapping"]["title"], "Current/Title")


if __name__ == "__main__":
    unittest.main()
