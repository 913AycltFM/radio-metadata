import csv
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from app import main


class OtsAVPlayLogInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_json_configuration_returns_offline_error(self):
        source = json.loads('{"id":"otsav-main","name":"OtsAV Main","input_type":"otsav","station_id":"main_fm","base_url":"/tmp/unused"}')
        source["input_config"] = "{invalid"
        result = await main.read_otsav_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        source = json.loads('{"id":"otsav-main","name":"OtsAV Main","input_type":"otsav","station_id":"main_fm","base_url":"/tmp/unused"}')
        source["input_config"] = "[]"
        result = await main.read_otsav_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    def source(self, config):
        return {
            "id": "otsav-main", "name": "OtsAV Main", "input_type": "otsav",
            "station_id": "main_fm", "base_url": config.get("otsav_path", ""),
            "input_config": json.dumps(config),
        }

    async def test_reads_latest_csv_row_using_header_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "today-playlog.csv"
            path.write_text(
                "Date,Artist,Title,Album,Duration\n"
                "2026-12-10 10:00:00,Earlier Artist,Earlier Song,Earlier Album,180\n"
                "2026-12-10 10:04:00,Current Artist,Current Song,Current Album,205\n",
                encoding="utf-8",
            )
            source = self.source({
                "otsav_path": str(path), "otsav_format": "csv",
                "otsav_csv_has_header": True, "otsav_csv_delimiter": ",",
                "otsav_csv_mapping": {
                    "timestamp": "Date", "artist": "Artist", "title": "Title",
                    "album": "Album", "duration": "Duration",
                },
            })
            result = await main.read_station(None, source, record_history=False)
        self.assertTrue(result["online"], result)
        self.assertEqual(result["input_type"], "otsav")
        self.assertEqual(result["artist"], "Current Artist")
        self.assertEqual(result["title"], "Current Song")
        self.assertEqual(result["album"], "Current Album")
        self.assertEqual(result["duration"], 205)
        self.assertEqual(result["received_at"], "2026-12-10T10:04:00+00:00")

    async def test_reads_headerless_csv_by_zero_based_column_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playlog.csv"
            path.write_text("2026-12-10 11:00:00,Artist A,Song A,210\n", encoding="utf-8")
            source = self.source({
                "otsav_path": str(path), "otsav_format": "csv",
                "otsav_csv_has_header": False, "otsav_csv_delimiter": ",",
                "otsav_csv_mapping": {"timestamp": "0", "artist": "1", "title": "2", "duration": "3"},
            })
            result = await main.read_station(None, source, record_history=False)
        self.assertTrue(result["online"], result)
        self.assertEqual(result["artist"], "Artist A")
        self.assertEqual(result["title"], "Song A")
        self.assertEqual(result["duration"], 210)

    async def test_reads_txt_using_user_supplied_named_capture_pattern(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playlog.txt"
            path.write_text(
                "2026-12-10 10:00:00 | First Artist | First Song\n"
                "2026-12-10 10:05:00 | Second Artist | Second Song\n",
                encoding="utf-8",
            )
            source = self.source({
                "otsav_path": str(path), "otsav_format": "txt",
                "otsav_text_pattern": r"(?P<timestamp>[^|]+)\|\s*(?P<artist>[^|]+)\|\s*(?P<title>.+)",
            })
            result = await main.read_station(None, source, record_history=False)
        self.assertTrue(result["online"], result)
        self.assertEqual(result["artist"], "Second Artist")
        self.assertEqual(result["title"], "Second Song")

    async def test_resolves_current_daily_csv_from_log_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            today = datetime.now().strftime("%Y-%m-%d")
            path = Path(directory) / f"{today}-playlog.csv"
            path.write_text("Artist,Title\nDaily Artist,Daily Song\n", encoding="utf-8")
            source = self.source({
                "otsav_path": directory, "otsav_format": "auto",
                "otsav_csv_has_header": True, "otsav_csv_delimiter": ",",
                "otsav_csv_mapping": {"artist": "Artist", "title": "Title"},
            })
            result = await main.read_station(None, source, record_history=False)
        self.assertTrue(result["online"], result)
        self.assertEqual(result["title"], "Daily Song")

    async def test_supports_semicolon_csv_delimiter(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playlog.csv"
            path.write_text("Artist;Title\nSemi Artist;Semi Song\n", encoding="utf-8")
            source = self.source({
                "otsav_path": str(path), "otsav_format": "csv",
                "otsav_csv_has_header": True, "otsav_csv_delimiter": ";",
                "otsav_csv_mapping": {"artist": "Artist", "title": "Title"},
            })
            result = await main.read_station(None, source, record_history=False)
        self.assertTrue(result["online"], result)
        self.assertEqual(result["title"], "Semi Song")

    async def test_reports_missing_file_and_empty_log(self):
        source = self.source({
            "otsav_path": "/no/such/otsav-playlog.csv", "otsav_format": "csv",
            "otsav_csv_has_header": True, "otsav_csv_mapping": {"artist": "Artist", "title": "Title"},
        })
        result = await main.read_station(None, source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("not found", result["error"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playlog.csv"
            path.write_text("", encoding="utf-8")
            source["base_url"] = str(path)
            source["input_config"] = json.dumps({
                "otsav_path": str(path), "otsav_format": "csv",
                "otsav_csv_has_header": True, "otsav_csv_mapping": {"artist": "Artist", "title": "Title"},
            })
            result = await main.read_station(None, source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("empty", result["error"])

    async def test_rejects_invalid_csv_field_mapping_shapes(self):
        invalid_mappings = [
            ([], "JSON object"),
            ({"title": "Title"}, "Artist"),
            ({"artist": "Artist"}, "Title"),
            ({"artist": [], "title": "Title"}, "non-empty text"),
            ({"artist": "Artist", "title": "Title", "unknown": "Other"}, "unsupported"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playlog.csv"
            path.write_text("Artist,Title\\nTest Artist,Test Song\\n", encoding="utf-8")
            for mapping, expected_error in invalid_mappings:
                with self.subTest(mapping=mapping):
                    source = self.source({
                        "otsav_path": str(path), "otsav_format": "csv",
                        "otsav_csv_has_header": True, "otsav_csv_delimiter": ",",
                        "otsav_csv_mapping": mapping,
                    })
                    result = await main.read_station(None, source, record_history=False)
                    self.assertFalse(result["online"])
                    self.assertIn(expected_error, result["error"])

    async def test_invalid_txt_pattern_must_capture_artist_and_title(self):
        with self.assertRaises(Exception):
            main.InputCreate(
                name="OtsAV", input_type="otsav", otsav_path="/srv/otsav/Logs",
                otsav_format="txt", otsav_text_pattern=r"(?P<artist>.+)",
            )

    async def test_create_saves_otsav_configuration(self):
        item = main.InputCreate(
            name="OtsAV Main", input_type="otsav", otsav_path="/srv/otsav/Logs",
            otsav_format="csv", otsav_csv_has_header=True,
            otsav_csv_mapping={"artist": "Artist", "title": "Title", "duration": "Duration"},
        )
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            response = await main.create_input(item)
        self.assertEqual(response["input"]["input_type"], "otsav")
        stored = save.call_args.args[0]
        self.assertEqual(stored["base_url"], "/srv/otsav/Logs")
        config = json.loads(stored["input_config"])
        self.assertEqual(config["otsav_path"], "/srv/otsav/Logs")
        self.assertEqual(config["otsav_format"], "csv")
        self.assertEqual(config["otsav_csv_mapping"]["title"], "Title")


if __name__ == "__main__":
    unittest.main()
