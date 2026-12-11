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


if __name__ == "__main__":
    unittest.main()
