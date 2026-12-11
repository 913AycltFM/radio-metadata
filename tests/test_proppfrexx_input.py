import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main


class ProppFrexxInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_json_configuration_returns_offline_error(self):
        source = self.source(Path('/tmp/unused'))
        source["input_config"] = "{invalid"
        result = await main.read_proppfrexx_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        source = self.source(Path('/tmp/unused'))
        source["input_config"] = "[]"
        result = await main.read_proppfrexx_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    def source(self, path, separator="|||"):
        return {
            "id": "proppfrexx-main",
            "name": "ProppFrexx Main",
            "input_type": "proppfrexx",
            "station_id": "main_fm",
            "base_url": str(path),
            "input_config": json.dumps({
                "proppfrexx_path": str(path),
                "proppfrexx_separator": separator,
            }),
        }

    async def test_reads_exec_write_file_export(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.txt"
            path.write_text(
                "Artist Example|||Song Example|||Album Example|||2026-12-10T18:30:00+00:00\n",
                encoding="utf-8",
            )
            with patch("app.main.record_now_playing", return_value=True) as record:
                result = await main.read_proppfrexx_input(self.source(path))
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Artist Example")
        self.assertEqual(result["title"], "Song Example")
        self.assertEqual(result["album"], "Album Example")
        self.assertEqual(result["received_at"], "2026-12-10T18:30:00+00:00")
        record.assert_called_once()

    async def test_custom_separator_and_utf8_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.txt"
            path.write_text("\ufeffArtist|Song|Album|2026-12-10T18:30:00+00:00", encoding="utf-8")
            with patch("app.main.record_now_playing", return_value=True):
                result = await main.read_proppfrexx_input(self.source(path, "|"))
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Song")

    async def test_empty_file_is_reported_as_no_current_track(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.txt"
            path.write_text("", encoding="utf-8")
            result = await main.read_proppfrexx_input(self.source(path))
        self.assertFalse(result["online"])
        self.assertIn("empty", result["error"].lower())

    async def test_missing_file_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.txt"
            result = await main.read_proppfrexx_input(self.source(path))
        self.assertFalse(result["online"])
        self.assertIn("not found", result["error"].lower())

    async def test_requires_absolute_path_and_station_id(self):
        with self.assertRaises(ValueError):
            main.InputCreate(
                name="ProppFrexx",
                input_type="proppfrexx",
                station_id="main_fm",
                proppfrexx_path="relative.txt",
            )
        with self.assertRaises(ValueError):
            main.InputCreate(
                name="ProppFrexx",
                input_type="proppfrexx",
                station_id="",
                proppfrexx_path="/mnt/proppfrexx/nowplaying.txt",
            )

    async def test_create_stores_file_path_and_separator(self):
        item = main.InputCreate(
            name="ProppFrexx Main",
            input_type="proppfrexx",
            station_id="main_fm",
            proppfrexx_path="/mnt/proppfrexx/nowplaying.txt",
            proppfrexx_separator="|||",
        )
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            response = await main.create_input(item)
        stored = save.call_args.args[0]
        self.assertEqual(response["input"]["input_type"], "proppfrexx")
        self.assertEqual(stored["base_url"], "/mnt/proppfrexx/nowplaying.txt")
        config = json.loads(stored["input_config"])
        self.assertEqual(config["proppfrexx_separator"], "|||")


if __name__ == "__main__":
    unittest.main()
