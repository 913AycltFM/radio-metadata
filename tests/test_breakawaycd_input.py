import json
import unittest
from unittest.mock import AsyncMock, patch

from app import main


class BreakawayCDInputTests(unittest.IsolatedAsyncioTestCase):
    def source(self, mapping=None):
        return {
            "id": "breakaway-main",
            "name": "BreakawayCD Main",
            "input_type": "breakawaycd",
            "station_id": "main_fm",
            "input_config": json.dumps({
                "mqtt_mapping": mapping or {
                    "artist": "track.artist",
                    "title": "track.title",
                    "album": "track.album",
                    "art": "track.cover",
                    "duration": "track.duration",
                }
            }),
        }

    async def test_json_mqtt_message_maps_nested_fields_and_dispatches(self):
        source = self.source()
        payload = json.dumps({
            "track": {
                "artist": "Artist Example",
                "title": "Song Example",
                "album": "Album Example",
                "cover": "https://example.test/cover.jpg",
                "duration": "00:03:32",
            }
        }).encode()
        with patch("app.main.record_now_playing", return_value=True), patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            await main._process_breakawaycd_message(source, payload)
        received = next(item for item in main.latest_stations if item["id"] == "breakaway-main")
        self.assertEqual(received["input_type"], "breakawaycd")
        self.assertEqual(received["station_id"], "main_fm")
        self.assertEqual(received["artist"], "Artist Example")
        self.assertEqual(received["title"], "Song Example")
        self.assertEqual(received["album"], "Album Example")
        self.assertEqual(received["art"], "https://example.test/cover.jpg")
        self.assertEqual(received["duration"], 212)
        dispatch.assert_awaited_once()

    async def test_message_without_mapped_title_is_ignored(self):
        source = self.source()
        payload = json.dumps({"track": {"artist": "Artist Only"}}).encode()
        with patch("app.main.record_now_playing") as record:
            await main._process_breakawaycd_message(source, payload)
        record.assert_not_called()

    async def test_invalid_json_is_ignored(self):
        with patch("app.main.record_now_playing") as record:
            await main._process_breakawaycd_message(self.source(), b"not-json")
        record.assert_not_called()

    async def test_invalid_configuration_and_mapping_shapes_are_ignored(self):
        cases = [
            ("[]", {"track": {"title": "Song"}}),
            (json.dumps({"mqtt_mapping": []}), {"track": {"title": "Song"}}),
            (json.dumps({"mqtt_mapping": {"title": ["track", "title"]}}), {"track": {"title": "Song"}}),
            (json.dumps({"mqtt_mapping": {"artist": "track.artist"}}), {"track": {"artist": "Artist"}}),
            (json.dumps({"mqtt_mapping": {"unknown": "track.value", "title": "track.title"}}), {"track": {"title": "Song"}}),
        ]
        with patch("app.main.record_now_playing") as record:
            for input_config, message in cases:
                source = self.source()
                source["input_config"] = input_config
                await main._process_breakawaycd_message(source, json.dumps(message).encode())
        record.assert_not_called()

    def test_create_requires_broker_topic_and_title_mapping(self):
        with self.assertRaises(ValueError):
            main.InputCreate(
                name="BreakawayCD", input_type="breakawaycd",
                mqtt_topic="breakaway/nowplaying",
            )
        with self.assertRaises(ValueError):
            main.InputCreate(
                name="BreakawayCD", input_type="breakawaycd",
                mqtt_host="localhost", mqtt_topic="breakaway/nowplaying",
                mqtt_mapping={"artist": "artist", "title": ""},
            )

    async def test_create_persists_mqtt_settings(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            item = main.InputCreate(
                name="BreakawayCD Main", input_type="breakawaycd",
                station_id="main_fm", mqtt_host="192.0.2.10",
                mqtt_port=1883, mqtt_topic="station/nowplaying",
                mqtt_username="radio", mqtt_password="secret",
                mqtt_mapping={"artist": "artist", "title": "title"},
            )
            response = await main.create_input(item)
        stored = save.call_args.args[0]
        config = json.loads(stored["input_config"])
        self.assertEqual(response["input"]["input_type"], "breakawaycd")
        self.assertEqual(stored["base_url"], "mqtt://192.0.2.10:1883/station/nowplaying")
        self.assertEqual(config["mqtt_topic"], "station/nowplaying")
        self.assertEqual(config["mqtt_password"], "secret")


if __name__ == "__main__":
    unittest.main()
