import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main


class ZaraRadioInputTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "CurrentSong.txt"
        self.path.write_text(r"C:\\Music\\Billy Joel\\Allentown.mp3", encoding="utf-8")

    def source(self, mode="title-artist", separator=" - "):
        return {
            "id": "zara-main",
            "name": "ZaraRadio Main",
            "input_type": "zararadio",
            "station_id": "main_fm",
            "base_url": str(self.path),
            "input_config": json.dumps({
                "zararadio_path": str(self.path),
                "zararadio_format": mode,
                "zararadio_separator": separator,
            }),
        }

    async def test_invalid_json_configuration_returns_offline_error(self):
        source = self.source()
        source["input_config"] = "{invalid"
        result = await main.read_zararadio_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        source = self.source()
        source["input_config"] = "[]"
        result = await main.read_zararadio_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    def test_filename_parser_supports_both_orders_and_windows_paths(self):
        self.assertEqual(
            main._parse_zararadio_filename(r"C:\\Music\\Billy Joel\\Allentown - Billy Joel.mp3", "title-artist", " - "),
            ("Allentown", "Billy Joel"),
        )
        self.assertEqual(
            main._parse_zararadio_filename(r"C:\\Music\\Billy Joel\\Billy Joel - Allentown.mp3", "artist-title", " - "),
            ("Allentown", "Billy Joel"),
        )

    async def test_reads_current_song_file_using_title_artist_format(self):
        self.path.write_text("Allentown - Billy Joel.mp3\n", encoding="utf-8")
        with patch("app.main.record_now_playing", return_value=True) as record:
            result = await main.read_zararadio_input(self.source())
        self.assertTrue(result["online"])
        self.assertEqual(result["station_id"], "main_fm")
        self.assertEqual(result["title"], "Allentown")
        self.assertEqual(result["artist"], "Billy Joel")
        self.assertEqual(result["filename"], "Allentown - Billy Joel.mp3")
        record.assert_called_once()

    async def test_reads_current_song_file_using_artist_title_format(self):
        self.path.write_text("Billy Joel - Allentown.mp3", encoding="utf-8")
        result = await main.read_zararadio_input(self.source("artist-title"), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Allentown")
        self.assertEqual(result["artist"], "Billy Joel")

    async def test_id3_mode_maps_tags_from_current_media_file(self):
        self.path.write_text(r"C:\\Music\\Allentown.mp3", encoding="utf-8")
        with patch("app.main._read_zararadio_id3", return_value={
            "title": "Allentown", "artist": "Billy Joel", "album": "The Nylon Curtain"
        }) as read_tags:
            result = await main.read_zararadio_input(self.source("id3"), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Allentown")
        self.assertEqual(result["artist"], "Billy Joel")
        self.assertEqual(result["album"], "The Nylon Curtain")
        read_tags.assert_called_once_with(r"C:\\Music\\Allentown.mp3")

    async def test_rejects_empty_file_and_missing_filename_separator(self):
        self.path.write_text("", encoding="utf-8")
        result = await main.read_zararadio_input(self.source(), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("empty", result["error"].lower())
        self.path.write_text("Allentown.mp3", encoding="utf-8")
        result = await main.read_zararadio_input(self.source(), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("separator", result["error"].lower())

    async def test_rejects_oversized_current_song_file(self):
        self.path.write_text("x" * 65537, encoding="utf-8")
        result = await main.read_zararadio_input(self.source(), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("64 KiB", result["error"])

    async def test_current_song_reader_stops_at_size_limit(self):
        self.path.write_bytes(b"A" * 65537)
        with self.assertRaisesRegex(ValueError, "64 KiB"):
            main._read_zararadio_current_song(str(self.path))

    async def test_rejects_blank_or_control_character_separator(self):
        for separator in ("   ", "\t", " -\x00 "):
            with self.subTest(separator=separator), self.assertRaises(Exception):
                main.InputCreate(
                    name="Zara", input_type="zararadio", station_id="main_fm",
                    zararadio_path=str(self.path), zararadio_separator=separator,
                )

    async def test_rejects_control_characters_in_filename_fields(self):
        for value in ("Allentown - Billy\x01Joel.mp3", " - Billy Joel.mp3"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                main._parse_zararadio_filename(value, "title-artist", " - ")

    def test_create_requires_station_and_absolute_current_song_path(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="Zara", input_type="zararadio", zararadio_path=str(self.path))
        with self.assertRaises(Exception):
            main.InputCreate(name="Zara", input_type="zararadio", station_id="main_fm", zararadio_path="CurrentSong.txt")
        item = main.InputCreate(
            name="Zara Main", input_type="zararadio",
            station_id="main_fm", zararadio_path=str(self.path),
            zararadio_format="artist-title",
        )
        self.assertEqual(item.zararadio_format, "artist-title")


if __name__ == "__main__":
    unittest.main()
