import unittest
from unittest.mock import AsyncMock, patch

from app import main


class ZenoFmInputTests(unittest.IsolatedAsyncioTestCase):
    def source(self):
        return {
            "id": "zenofm-main",
            "name": "Zeno Main",
            "input_type": "zenofm",
            "station_id": "main_fm",
        }

    def test_configuration_requires_station_and_mount_point(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="Zeno", input_type="zenofm")
        with self.assertRaises(Exception):
            main.InputCreate(
                name="Zeno", input_type="zenofm",
                station_id="main_fm",
            )
        item = main.InputCreate(
            name="Zeno Main", input_type="zenofm",
            station_id="main_fm", zenofm_mount_point="yn65fsaurfhvv",
        )
        payload = main.input_payload(item)
        self.assertEqual(
            payload["base_url"],
            "https://api.zeno.fm/mounts/metadata/subscribe/yn65fsaurfhvv",
        )
        self.assertEqual(payload["station_id"], "main_fm")
        self.assertIn('"zenofm_mount_point": "yn65fsaurfhvv"', payload["input_config"])

    def test_mount_point_rejects_path_or_url(self):
        with self.assertRaises(Exception):
            main.InputCreate(
                name="Zeno", input_type="zenofm",
                station_id="main_fm",
                zenofm_mount_point="https://api.zeno.fm/mounts/metadata/subscribe/abc",
            )

    def test_parses_artist_and_title_from_stream_title(self):
        parsed = main.parse_zenofm_event('{"streamTitle":"Pat Benatar - We Belong"}')
        self.assertEqual(parsed, {"artist": "Pat Benatar", "title": "We Belong"})

    def test_parses_title_without_artist(self):
        parsed = main.parse_zenofm_event('{"streamTitle":"Station ID"}')
        self.assertEqual(parsed, {"artist": "", "title": "Station ID"})

    def test_ignores_empty_metadata_event(self):
        self.assertIsNone(main.parse_zenofm_event('{"status":"connected"}'))

    def test_rejects_invalid_event_json(self):
        with self.assertRaises(ValueError):
            main.parse_zenofm_event("not-json")

    async def test_records_and_dispatches_changed_track(self):
        with patch("app.main.record_now_playing", return_value=True) as record, \
             patch("app.main.dispatch_metadata", new_callable=AsyncMock) as dispatch:
            accepted = await main.process_zenofm_event(
                self.source(),
                {"artist": "Pat Benatar", "title": "We Belong"},
            )
        self.assertTrue(accepted)
        metadata = record.call_args.args[0]
        self.assertEqual(metadata["station_id"], "main_fm")
        self.assertEqual(metadata["artist"], "Pat Benatar")
        self.assertEqual(metadata["title"], "We Belong")
        dispatch.assert_awaited_once()

    async def test_unchanged_track_is_not_dispatched(self):
        with patch("app.main.record_now_playing", return_value=False), \
             patch("app.main.dispatch_metadata", new_callable=AsyncMock) as dispatch:
            accepted = await main.process_zenofm_event(
                self.source(),
                {"artist": "Pat Benatar", "title": "We Belong"},
            )
        self.assertTrue(accepted)
        dispatch.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
