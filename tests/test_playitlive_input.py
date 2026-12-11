import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main


class PlayItLiveInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_json_configuration_returns_offline_error(self):
        source = self.source(Path('/tmp/unused'))
        source["input_config"] = "{invalid"
        result = await main.read_playitlive_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        source = self.source(Path('/tmp/unused'))
        source["input_config"] = "[]"
        result = await main.read_playitlive_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    def source(self, path, separator="|||"):
        return {
            "id": "playitlive-main", "name": "PlayIt Live Main",
            "input_type": "playitlive", "station_id": "main_fm",
            "base_url": str(path),
            "input_config": json.dumps({
                "playitlive_path": str(path),
                "playitlive_separator": separator,
            }),
        }

    async def test_reads_documented_now_playing_template(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.txt"
            path.write_text(
                "Artist Example|||Song Example|||Pop|||212|||Song|||2026-12-10T17:30:00Z\n",
                encoding="utf-8",
            )
            result = await main.read_station(None, self.source(path), record_history=False)
        self.assertTrue(result["online"], result)
        self.assertEqual(result["artist"], "Artist Example")
        self.assertEqual(result["title"], "Song Example")
        self.assertEqual(result["genre"], "Pop")
        self.assertEqual(result["duration"], 212)
        self.assertEqual(result["asset_type"], "Song")
        self.assertEqual(result["received_at"], "2026-12-10T17:30:00+00:00")

    async def test_supports_custom_separator(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.txt"
            path.write_text("Artist A~Song A~Rock~180~Song~\n", encoding="utf-8")
            result = await main.read_station(None, self.source(path, "~"), record_history=False)
        self.assertTrue(result["online"], result)
        self.assertEqual(result["artist"], "Artist A")
        self.assertEqual(result["title"], "Song A")

    async def test_missing_or_empty_file_reports_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.txt"
            result = await main.read_station(None, self.source(path), record_history=False)
            self.assertFalse(result["online"])
            self.assertIn("not found", result["error"])
            path.write_text("", encoding="utf-8")
            result = await main.read_station(None, self.source(path), record_history=False)
            self.assertFalse(result["online"])
            self.assertIn("empty", result["error"])

    async def test_rejects_template_without_artist_and_title(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.txt"
            path.write_text("Only one field", encoding="utf-8")
            result = await main.read_station(None, self.source(path), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("does not match", result["error"])

    async def test_create_saves_playitlive_configuration(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            item = main.InputCreate(
                name="PlayIt Live Main", input_type="playitlive",
                playitlive_path="/mnt/playitlive/nowplaying.txt",
                playitlive_separator="|||",
            )
            response = await main.create_input(item)
        self.assertEqual(response["input"]["input_type"], "playitlive")
        stored = save.call_args.args[0]
        self.assertEqual(stored["base_url"], "/mnt/playitlive/nowplaying.txt")
        config = json.loads(stored["input_config"])
        self.assertEqual(config["playitlive_separator"], "|||")


if __name__ == "__main__":
    unittest.main()
