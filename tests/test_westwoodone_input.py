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

    def test_rejects_invalid_delimited_column_mapping_values(self):
        invalid_mappings = [
            ({"artist": 1}, "title column"),
            ({"title": 0}, "artist column"),
            ({"title": "0", "artist": 1}, "title column"),
            ({"title": 0, "artist": True}, "artist column"),
            ({"title": 0, "artist": 1, "duration": -1}, "duration column"),
            ({"title": 0, "artist": 1, "unknown": 2}, "unsupported field"),
        ]
        for mapping, expected_error in invalid_mappings:
            with self.subTest(mapping=mapping), self.assertRaisesRegex(ValueError, expected_error):
                parse_westwoodone_datagram(
                    "Rodeo,Garth Brooks,213",
                    format_mode="delimited",
                    mapping=mapping,
                )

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


    def test_accepts_utf8_bom_and_null_terminated_dps_packet(self):
        parsed = parse_westwoodone_datagram(b"\xef\xbb\xbfDPS=Now Playing Rodeo by Garth Brooks\x00")
        self.assertEqual(parsed["title"], "Rodeo")
        self.assertEqual(parsed["artist"], "Garth Brooks")

    def test_rejects_invalid_clock_duration_components(self):
        for value in ("1:99", "1:60:00"):
            parsed = parse_westwoodone_datagram(
                f"Rodeo,Garth Brooks,{value}",
                format_mode="delimited",
                mapping={"title": 0, "artist": 1, "duration": 2},
            )
            self.assertIsNone(parsed["duration"])

    def test_rejects_fractional_and_out_of_range_numeric_durations(self):
        for value in ("12.5", "-1", "86401"):
            parsed = parse_westwoodone_datagram(
                f"Rodeo,Garth Brooks,{value}",
                format_mode="delimited",
                mapping={"title": 0, "artist": 1, "duration": 2},
            )
            self.assertIsNone(parsed["duration"])

    def test_invalid_configured_dps_regex_returns_clear_error(self):
        with self.assertRaisesRegex(ValueError, "pattern is invalid"):
            parse_westwoodone_datagram("DPS=Rodeo by Garth Brooks", format_mode="dps", dps_pattern="(")

    def test_rejects_blank_title_and_artist(self):
        for payload in (",Garth Brooks", "Rodeo,"):
            with self.assertRaisesRegex(ValueError, "both a non-empty title and artist"):
                parse_westwoodone_datagram(
                    payload,
                    format_mode="delimited",
                    mapping={"title": 0, "artist": 1},
                )


class WestwoodOneDatagramConfigurationTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_non_object_configuration(self):
        for input_config in ("{", "[]"):
            source = {
                "id": "westwood-main", "name": "Westwood Main",
                "station_id": "main_fm", "input_config": input_config,
            }
            with self.subTest(input_config=input_config), self.assertRaises(ValueError):
                await main.process_westwoodone_datagram(source, b"Rodeo,Garth Brooks")

    async def test_rejects_non_object_field_mapping(self):
        source = {
            "id": "westwood-main", "name": "Westwood Main",
            "station_id": "main_fm",
            "input_config": json.dumps({"westwoodone_mapping": []}),
        }
        with self.assertRaisesRegex(ValueError, "field mapping must be a JSON object"):
            await main.process_westwoodone_datagram(source, b"Rodeo,Garth Brooks")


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
