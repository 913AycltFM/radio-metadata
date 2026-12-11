import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main


class PlayoutONEStandardInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_json_configuration_returns_offline_error(self):
        source = self.source(Path('/tmp/unused'))
        source["input_config"] = "{invalid"
        result = await main.read_playoutone_standard_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        source = self.source(Path('/tmp/unused'))
        source["input_config"] = "[]"
        result = await main.read_playoutone_standard_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    def source(self, path, separator="|||"):
        return {
            "id": "playoutone-standard-main",
            "name": "PlayoutONE Standard Main",
            "input_type": "playoutone_standard",
            "station_id": "main_fm",
            "base_url": str(path),
            "input_config": json.dumps({
                "playoutone_standard_path": str(path),
                "playoutone_standard_separator": separator,
            }),
        }

    async def test_reads_standard_text_file_and_maps_supported_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.txt"
            path.write_text(
                "Artist Example|||Song Example|||Album Example|||2026-12-10T18:30:00Z\n",
                encoding="utf-8",
            )
            source = self.source(path)
            with patch("app.main.record_now_playing", return_value=True) as record:
                result = await main.read_playoutone_standard_input(source)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Artist Example")
        self.assertEqual(result["title"], "Song Example")
        self.assertEqual(result["album"], "Album Example")
        self.assertEqual(result["received_at"], "2026-12-10T18:30:00+00:00")
        record.assert_called_once()

    async def test_accepts_custom_separator_and_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.txt"
            path.write_text("\ufeffArtist|Song|Album|2026-12-10T18:30:00+00:00", encoding="utf-8")
            with patch("app.main.record_now_playing", return_value=True):
                result = await main.read_playoutone_standard_input(self.source(path, "|"))
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Song")

    async def test_rejects_missing_title(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.txt"
            path.write_text("Artist|||", encoding="utf-8")
            result = await main.read_playoutone_standard_input(self.source(path))
        self.assertFalse(result["online"])
        self.assertIn("title", result["error"].lower())

    async def test_rejects_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.txt"
            result = await main.read_playoutone_standard_input(self.source(path))
        self.assertFalse(result["online"])
        self.assertIn("not found", result["error"].lower())

    async def test_create_requires_station_id_and_absolute_file_path(self):
        with self.assertRaises(ValueError):
            main.InputCreate(
                name="PlayoutONE Standard",
                input_type="playoutone_standard",
                station_id="main_fm",
                playoutone_standard_path="relative.txt",
            )
        item = main.InputCreate(
            name="PlayoutONE Standard",
            input_type="playoutone_standard",
            station_id="main_fm",
            playoutone_standard_path="/mnt/playoutone/nowplaying.txt",
            playoutone_standard_separator="|||",
        )
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            response = await main.create_input(item)
        stored = save.call_args.args[0]
        self.assertEqual(response["input"]["input_type"], "playoutone_standard")
        self.assertEqual(stored["base_url"], "/mnt/playoutone/nowplaying.txt")
        config = json.loads(stored["input_config"])
        self.assertEqual(config["playoutone_standard_separator"], "|||")


if __name__ == "__main__":
    unittest.main()
