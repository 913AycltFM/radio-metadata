import json
import unittest
from unittest.mock import patch

from app import main
from app.inputs.westwoodone import parse_westwoodone_datagram


class WestwoodOneParserTests(unittest.TestCase):
    def test_auto_detects_dps_template_text(self):
        parsed = parse_westwoodone_datagram("DPS=Now Playing Rodeo by Garth Brooks")
        self.assertEqual(parsed, {"title": "Rodeo", "artist": "Garth Brooks", "duration": None})

    def test_dps_regex_can_extract_duration(self):
        parsed = parse_westwoodone_datagram(
            "DPS=Rodeo|Garth Brooks|03:53",
            format_mode="dps",
            dps_pattern=r"DPS=(?P<title>[^|]+)\|(?P<artist>[^|]+)\|(?P<duration>.+)",
        )
        self.assertEqual(parsed["title"], "Rodeo")
        self.assertEqual(parsed["artist"], "Garth Brooks")
        self.assertEqual(parsed["duration"], 233)

    def test_delimited_mapping_supports_csv_quoting_and_column_order(self):
        parsed = parse_westwoodone_datagram(
            '"Uptown Funk","Mark Ronson & Bruno Mars","03:53"',
            format_mode="delimited",
            mapping={"title": 0, "artist": 1, "duration": 2},
        )
        self.assertEqual(parsed["title"], "Uptown Funk")
        self.assertEqual(parsed["artist"], "Mark Ronson & Bruno Mars")
        self.assertEqual(parsed["duration"], 233)

    def test_delimited_mapping_can_reverse_columns_and_choose_separator(self):
        parsed = parse_westwoodone_datagram(
            "Mark Ronson;Uptown Funk;213",
            format_mode="delimited",
            delimiter=";",
            mapping={"artist": 0, "title": 1, "duration": 2},
        )
        self.assertEqual(parsed["artist"], "Mark Ronson")
        self.assertEqual(parsed["title"], "Uptown Funk")
        self.assertEqual(parsed["duration"], 213)

    def test_rejects_missing_artist_or_title_and_unknown_format(self):
        with self.assertRaisesRegex(ValueError, "did not match the configured named-group pattern"):
            parse_westwoodone_datagram("DPS=Rodeo", format_mode="dps")
        with self.assertRaisesRegex(ValueError, "Choose Auto"):
            parse_westwoodone_datagram("Rodeo,Garth", format_mode="invalid")

    def test_rejects_oversized_and_invalid_utf8_datagrams(self):
        with self.assertRaisesRegex(ValueError, "8 KiB"):
            parse_westwoodone_datagram("x" * 8193)
        with self.assertRaises(UnicodeDecodeError):
            parse_westwoodone_datagram(b"\xff\xfe")


class WestwoodOneInputConfigurationTests(unittest.TestCase):
    def test_create_input_requires_station_and_persists_udp_settings(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            item = main.InputCreate(
                name="WestwoodOne Main",
                input_type="westwoodone",
                station_id="main_fm",
                westwoodone_port=54575,
                westwoodone_format="delimited",
                westwoodone_delimiter=";",
                westwoodone_mapping={"title": 1, "artist": 0, "duration": 2},
            )
            response = main.input_payload(item)
        config = json.loads(response["input_config"])
        self.assertEqual(response["base_url"], "udp://0.0.0.0:54575")
        self.assertEqual(config["westwoodone_port"], 54575)
        self.assertEqual(config["westwoodone_delimiter"], ";")
        self.assertEqual(config["westwoodone_mapping"]["title"], 1)

    def test_create_rejects_invalid_station_port_mapping_and_regex(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="WestwoodOne", input_type="westwoodone")
        with self.assertRaises(Exception):
            main.InputCreate(name="WestwoodOne", input_type="westwoodone", station_id="main_fm", westwoodone_port=80)
        with self.assertRaises(Exception):
            main.InputCreate(name="WestwoodOne", input_type="westwoodone", station_id="main_fm", westwoodone_mapping={"title": -1, "artist": 1})
        with self.assertRaises(Exception):
            main.InputCreate(name="WestwoodOne", input_type="westwoodone", station_id="main_fm", westwoodone_dps_pattern="invalid")
