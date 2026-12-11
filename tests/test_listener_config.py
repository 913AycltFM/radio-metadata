import json
import unittest
from unittest.mock import patch

from app import main


class ListenerConfigurationTests(unittest.TestCase):
    def test_tcp_listener_filter_skips_bad_input_and_keeps_valid_peer(self):
        invalid_json = {
            "id": "bad-json", "input_type": "playoutone", "enabled": True,
            "input_config": "{",
        }
        non_object = {
            "id": "not-object", "input_type": "playoutone", "enabled": True,
            "input_config": "[]",
        }
        invalid_port = {
            "id": "bad-port", "input_type": "playoutone", "enabled": True,
            "input_config": json.dumps({"playoutone_port": 70000}),
        }
        valid = {
            "id": "valid", "input_type": "playoutone", "enabled": True,
            "input_config": json.dumps({"playoutone_port": 3610}),
        }
        unrelated = {
            "id": "other", "input_type": "rcszetta", "enabled": True,
            "input_config": "{}",
        }
        with patch("app.main.list_inputs", return_value=[invalid_json, non_object, invalid_port, valid, unrelated]), \
             patch("app.main.logger.warning") as warning:
            result = main._configured_tcp_listener_inputs("playoutone", "playoutone_port", 3601)
        self.assertEqual([item["id"] for item in result], ["valid"])
        self.assertEqual(warning.call_count, 3)

    def test_tcp_listener_filter_uses_default_port_when_not_set(self):
        source = {
            "id": "default-port", "input_type": "megaseg", "enabled": True,
            "input_config": "{}",
        }
        with patch("app.main.list_inputs", return_value=[source]):
            self.assertEqual(
                main._configured_tcp_listener_inputs("megaseg", "megaseg_tcp_port", 9001),
                [source],
            )

    def test_tcp_listener_filter_skips_non_integer_port(self):
        source = {
            "id": "bad-port", "input_type": "scottstudio", "enabled": True,
            "input_config": json.dumps({"scottstudio_port": "not-a-port"}),
        }
        with patch("app.main.list_inputs", return_value=[source]), \
             patch("app.main.logger.warning") as warning:
            self.assertEqual(
                main._configured_tcp_listener_inputs("scottstudio", "scottstudio_port", 5005),
                [],
            )
        warning.assert_called_once()


    def test_wideorbit_filter_reads_tcp_mode_and_ports_from_input_config(self):
        source = {
            "id": "wideorbit-tcp", "input_type": "wideorbit", "enabled": True,
            "input_config": json.dumps({
                "wideorbit_mode": "tcp",
                "wideorbit_nowplaying_port": 12350,
                "wideorbit_upcoming_port": 12351,
            }),
        }
        with patch("app.main.list_inputs", return_value=[source]):
            result = main._configured_wideorbit_inputs()
        self.assertEqual([(item["id"], now, upcoming) for item, now, upcoming in result],
                         [("wideorbit-tcp", 12350, 12351)])

    def test_wideorbit_filter_skips_file_mode_and_invalid_configs_without_blocking_peers(self):
        file_mode = {
            "id": "wideorbit-file", "input_type": "wideorbit", "enabled": True,
            "input_config": json.dumps({"wideorbit_mode": "file"}),
        }
        bad_json = {
            "id": "wideorbit-bad-json", "input_type": "wideorbit", "enabled": True,
            "input_config": "{",
        }
        bad_port = {
            "id": "wideorbit-bad-port", "input_type": "wideorbit", "enabled": True,
            "input_config": json.dumps({"wideorbit_mode": "tcp", "wideorbit_nowplaying_port": "bad"}),
        }
        valid = {
            "id": "wideorbit-valid", "input_type": "wideorbit", "enabled": True,
            "input_config": json.dumps({"wideorbit_mode": "tcp", "wideorbit_nowplaying_port": 12352,
                                        "wideorbit_upcoming_port": None}),
        }
        with patch("app.main.list_inputs", return_value=[file_mode, bad_json, bad_port, valid]) as _inputs, patch("app.main.logger.warning") as warning:
            result = main._configured_wideorbit_inputs()
        self.assertEqual([(item["id"], now, upcoming) for item, now, upcoming in result],
                         [("wideorbit-valid", 12352, None)])
        self.assertEqual(warning.call_count, 2)

    def test_wideorbit_filter_rejects_duplicate_or_out_of_range_ports(self):
        duplicate = {
            "id": "wideorbit-duplicate", "input_type": "wideorbit", "enabled": True,
            "input_config": json.dumps({"wideorbit_mode": "tcp", "wideorbit_nowplaying_port": 12353,
                                        "wideorbit_upcoming_port": 12353}),
        }
        out_of_range = {
            "id": "wideorbit-range", "input_type": "wideorbit", "enabled": True,
            "input_config": json.dumps({"wideorbit_mode": "tcp", "wideorbit_nowplaying_port": 99999}),
        }
        with patch("app.main.list_inputs", return_value=[duplicate, out_of_range]) as _inputs, patch("app.main.logger.warning") as warning:
            self.assertEqual(main._configured_wideorbit_inputs(), [])
        self.assertEqual(warning.call_count, 2)



    def test_westwoodone_filter_uses_default_port_and_configured_udp_port(self):
        default = {
            "id": "westwood-default", "input_type": "westwoodone", "enabled": True,
            "input_config": "{}",
        }
        custom = {
            "id": "westwood-custom", "input_type": "westwoodone", "enabled": True,
            "input_config": json.dumps({"westwoodone_port": 54600}),
        }
        with patch("app.main.list_inputs", return_value=[default, custom]):
            result = main._configured_westwoodone_inputs()
        self.assertEqual([(item["id"], port) for item, port in result],
                         [("westwood-default", 54574), ("westwood-custom", 54600)])

    def test_westwoodone_filter_skips_invalid_config_without_blocking_valid_peer(self):
        invalid_json = {
            "id": "westwood-bad-json", "input_type": "westwoodone", "enabled": True,
            "input_config": "{",
        }
        non_object = {
            "id": "westwood-not-object", "input_type": "westwoodone", "enabled": True,
            "input_config": "[]",
        }
        invalid_port = {
            "id": "westwood-bad-port", "input_type": "westwoodone", "enabled": True,
            "input_config": json.dumps({"westwoodone_port": 70000}),
        }
        valid = {
            "id": "westwood-valid", "input_type": "westwoodone", "enabled": True,
            "input_config": json.dumps({"westwoodone_port": 54575}),
        }
        with patch("app.main.list_inputs", return_value=[invalid_json, non_object, invalid_port, valid]), patch("app.main.logger.warning") as warning:
            result = main._configured_westwoodone_inputs()
        self.assertEqual([(item["id"], port) for item, port in result], [("westwood-valid", 54575)])
        self.assertEqual(warning.call_count, 3)



    def test_tcp_client_filter_validates_rivendell_and_audiovault_independently(self):
        valid_rivendell = {
            "id": "rivendell-valid", "input_type": "rivendell", "enabled": True,
            "input_config": json.dumps({"rivendell_host": "127.0.0.1", "rivendell_port": 34290}),
        }
        bad_rivendell = {
            "id": "rivendell-bad", "input_type": "rivendell", "enabled": True,
            "input_config": "{",
        }
        valid_audiovault = {
            "id": "audiovault-valid", "input_type": "audiovault", "enabled": True,
            "input_config": json.dumps({"audiovault_host": "localhost"}),
        }
        missing_host = {
            "id": "audiovault-no-host", "input_type": "audiovault", "enabled": True,
            "input_config": json.dumps({"audiovault_port": 4321}),
        }
        with patch("app.main.list_inputs", return_value=[valid_rivendell, bad_rivendell, valid_audiovault, missing_host]), patch("app.main.logger.warning") as warning:
            rivendell = main._configured_tcp_client_inputs("rivendell", "rivendell_host", "rivendell_port", 34289)
            audiovault = main._configured_tcp_client_inputs("audiovault", "audiovault_host", "audiovault_port", 4321)
        self.assertEqual([(item["id"], host, port) for item, host, port in rivendell],
                         [("rivendell-valid", "127.0.0.1", 34290)])
        self.assertEqual([(item["id"], host, port) for item, host, port in audiovault],
                         [("audiovault-valid", "localhost", 4321)])
        self.assertEqual(warning.call_count, 2)

    def test_tcp_client_filter_rejects_non_object_and_invalid_ports(self):
        non_object = {
            "id": "rivendell-array", "input_type": "rivendell", "enabled": True,
            "input_config": "[]",
        }
        bad_port = {
            "id": "rivendell-port", "input_type": "rivendell", "enabled": True,
            "input_config": json.dumps({"rivendell_host": "localhost", "rivendell_port": 70000}),
        }
        with patch("app.main.list_inputs", return_value=[non_object, bad_port]), patch("app.main.logger.warning") as warning:
            result = main._configured_tcp_client_inputs("rivendell", "rivendell_host", "rivendell_port", 34289)
        self.assertEqual(result, [])
        self.assertEqual(warning.call_count, 2)


class ReadStationConfigurationTests(unittest.IsolatedAsyncioTestCase):
    async def test_malformed_push_and_vendor_configs_return_clear_offline_errors(self):
        for input_type in ("wideorbit", "skylla", "rcsnexgen", "westwoodone", "myriadocp_tcp", "arrakis_apex", "dalet_galaxy", "genesys", "iautomate_radio", "live365", "radio_cloud"):
            with self.subTest(input_type=input_type):
                source = {
                    "id": f"bad-{input_type}", "name": input_type,
                    "input_type": input_type, "input_config": "{",
                }
                result = await main.read_station(None, source)
                self.assertFalse(result["online"])
                self.assertIn("configuration is invalid", result["error"])

    async def test_non_object_push_and_vendor_configs_return_clear_offline_errors(self):
        for input_type in ("wideorbit", "skylla", "rcsnexgen", "westwoodone", "myriadocp_tcp", "arrakis_apex", "dalet_galaxy", "genesys", "iautomate_radio", "live365", "radio_cloud"):
            with self.subTest(input_type=input_type):
                source = {
                    "id": f"array-{input_type}", "name": input_type,
                    "input_type": input_type, "input_config": "[]",
                }
                result = await main.read_station(None, source)
                self.assertFalse(result["online"])
                self.assertIn("configuration must be a JSON object", result["error"])


class BreakawayMQTTConfigurationTests(unittest.TestCase):
    def test_breakaway_filter_keeps_valid_peer_and_skips_invalid_sources(self):
        valid = {
            "id": "mqtt-good", "input_type": "breakawaycd", "enabled": True,
            "input_config": json.dumps({"mqtt_host": "broker.example", "mqtt_topic": "station/now", "mqtt_port": 1883, "mqtt_qos": 1}),
        }
        invalid_sources = [
            {"id": "mqtt-json", "input_type": "breakawaycd", "enabled": True, "input_config": "{"},
            {"id": "mqtt-array", "input_type": "breakawaycd", "enabled": True, "input_config": "[]"},
            {"id": "mqtt-no-host", "input_type": "breakawaycd", "enabled": True, "input_config": json.dumps({"mqtt_topic": "station/now"})},
            {"id": "mqtt-bad-port", "input_type": "breakawaycd", "enabled": True, "input_config": json.dumps({"mqtt_host": "broker", "mqtt_topic": "station/now", "mqtt_port": 70000})},
            {"id": "mqtt-bad-qos", "input_type": "breakawaycd", "enabled": True, "input_config": json.dumps({"mqtt_host": "broker", "mqtt_topic": "station/now", "mqtt_qos": 3})},
        ]
        with patch.object(main, "list_inputs", return_value=[*invalid_sources, valid]):
            configured = main._configured_breakawaycd_inputs()
        self.assertEqual([item["id"] for item, _ in configured], ["mqtt-good"])
        self.assertEqual(configured[0][1]["mqtt_qos"], 1)

    def test_breakaway_filter_ignores_disabled_and_other_input_types(self):
        items = [
            {"id": "disabled", "input_type": "breakawaycd", "enabled": False, "input_config": "{"},
            {"id": "other", "input_type": "http", "enabled": True, "input_config": "{"},
        ]
        with patch.object(main, "list_inputs", return_value=items):
            self.assertEqual(main._configured_breakawaycd_inputs(), [])


class ZenoFMConfigurationTests(unittest.TestCase):
    def test_zeno_filter_keeps_valid_peer_and_skips_invalid_configs(self):
        valid = {
            "id": "zeno-good", "input_type": "zenofm", "enabled": True,
            "input_config": json.dumps({"zenofm_mount_point": "yn65fsaurfhvv"}),
        }
        invalid = [
            {"id": "bad-json", "input_type": "zenofm", "enabled": True, "input_config": "{"},
            {"id": "bad-shape", "input_type": "zenofm", "enabled": True, "input_config": "[]"},
            {"id": "no-mount", "input_type": "zenofm", "enabled": True, "input_config": "{}"},
            {"id": "bad-mount", "input_type": "zenofm", "enabled": True, "input_config": json.dumps({"zenofm_mount_point": "https://example.com/mount"})},
        ]
        with patch.object(main, "list_inputs", return_value=[*invalid, valid]):
            configured = main._configured_zenofm_inputs()
        self.assertEqual([item["id"] for item, _ in configured], ["zeno-good"])
        self.assertEqual(configured[0][1], "yn65fsaurfhvv")

    def test_zeno_filter_ignores_disabled_and_other_input_types(self):
        items = [
            {"id": "disabled", "input_type": "zenofm", "enabled": False, "input_config": "{"},
            {"id": "other", "input_type": "http", "enabled": True, "input_config": "{"},
        ]
        with patch.object(main, "list_inputs", return_value=items):
            self.assertEqual(main._configured_zenofm_inputs(), [])


if __name__ == "__main__":
    unittest.main()
