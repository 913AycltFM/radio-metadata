import json
import tempfile
import unittest
from pathlib import Path

from app.main import InputCreate, input_payload, read_radiodj_input


class RadioDJInputTests(unittest.IsolatedAsyncioTestCase):
    def make_source(self, path, separator=" - "):
        return {
            "id": "radiodj-main",
            "name": "RadioDJ Main",
            "base_url": str(path),
            "input_config": json.dumps({
                "file_path": str(path),
                "radiodj_separator": separator,
            }),
        }

    async def test_invalid_json_configuration_returns_offline_error(self):
        source = self.make_source(Path("/tmp/unused"))
        source["input_config"] = "{invalid"
        result = await read_radiodj_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        source = self.make_source(Path("/tmp/unused"))
        source["input_config"] = "[]"
        result = await read_radiodj_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    async def test_reads_artist_and_title_from_plugin_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nowplaying.txt"
            path.write_text("Artist Name - Track Title\n", encoding="utf-8")
            result = await read_radiodj_input(self.make_source(path), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Artist Name")
        self.assertEqual(result["title"], "Track Title")
        self.assertEqual(result["input_type"], "radiodj")

    async def test_supports_custom_separator(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nowplaying.txt"
            path.write_text("Artist Name | Track Title", encoding="utf-8")
            result = await read_radiodj_input(self.make_source(path, " | "), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Artist Name")
        self.assertEqual(result["title"], "Track Title")

    async def test_accepts_title_only_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nowplaying.txt"
            path.write_text("Station identification", encoding="utf-8")
            result = await read_radiodj_input(self.make_source(path), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "")
        self.assertEqual(result["title"], "Station identification")

    async def test_reports_empty_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nowplaying.txt"
            path.write_text("", encoding="utf-8")
            result = await read_radiodj_input(self.make_source(path), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("empty", result["error"])

    async def test_rejects_oversized_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nowplaying.txt"
            path.write_bytes(b"x" * 65537)
            result = await read_radiodj_input(self.make_source(path), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("64 KiB", result["error"])

    async def test_reports_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "missing.txt"
            result = await read_radiodj_input(self.make_source(path), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("No such file", result["error"])

    def test_configuration_requires_absolute_file_path(self):
        with self.assertRaises(ValueError):
            InputCreate(name="RadioDJ", input_type="radiodj", file_path="nowplaying.txt")
        item = InputCreate(
            name="RadioDJ Main",
            input_type="radiodj",
            file_path="/var/lib/radio-metadata/nowplaying.txt",
            radiodj_separator=" | ",
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "/var/lib/radio-metadata/nowplaying.txt")
        self.assertEqual(config["file_path"], "/var/lib/radio-metadata/nowplaying.txt")
        self.assertEqual(config["radiodj_separator"], " | ")


if __name__ == "__main__":
    unittest.main()
