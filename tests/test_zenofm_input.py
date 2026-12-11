import asyncio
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


    async def test_sse_worker_subscribes_and_processes_metadata_event(self):
        class FakeResponse:
            headers = {"content-type": "text/event-stream; charset=utf-8"}

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            def raise_for_status(self):
                return None

            async def aiter_lines(self):
                for line in (
                    ": keep-alive",
                    'data: {"streamTitle":"Pat Benatar - We Belong"}',
                    "",
                ):
                    yield line
                raise asyncio.CancelledError()

        class FakeClient:
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                self.request = None

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            def stream(self, method, url, headers):
                self.request = (method, url, headers)
                return FakeResponse()

        fake_client = FakeClient()
        source = {**self.source(), "zenofm_mount_point": "yn65fsaurfhvv"}
        with patch("app.main.httpx.AsyncClient", return_value=fake_client), \
             patch("app.main.process_zenofm_event", new_callable=AsyncMock) as process:
            with self.assertRaises(asyncio.CancelledError):
                await main._zenofm_feed_worker({
                    **source,
                })

        self.assertEqual(
            fake_client.request,
            (
                "GET",
                "https://api.zeno.fm/mounts/metadata/subscribe/yn65fsaurfhvv",
                {"Accept": "text/event-stream", "Cache-Control": "no-cache"},
            ),
        )
        process.assert_awaited_once_with(
            source,
            {"artist": "Pat Benatar", "title": "We Belong"},
        )

    async def test_sse_worker_joins_multiple_data_lines_into_one_event(self):
        class FakeResponse:
            headers = {"content-type": "text/event-stream"}

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            def raise_for_status(self):
                return None

            async def aiter_lines(self):
                for line in ('data: {"streamTitle":', 'data: "Artist - Song"}', ""):
                    yield line
                raise asyncio.CancelledError()

        class FakeClient:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            def __init__(self, **kwargs):
                pass

            def stream(self, *args, **kwargs):
                return FakeResponse()

        source = {**self.source(), "zenofm_mount_point": "mount123"}
        with patch("app.main.httpx.AsyncClient", FakeClient), \
             patch("app.main.process_zenofm_event", new_callable=AsyncMock) as process:
            with self.assertRaises(asyncio.CancelledError):
                await main._zenofm_feed_worker({
                    **source,
                })

        process.assert_awaited_once_with(
            source,
            {"artist": "Artist", "title": "Song"},
        )


if __name__ == "__main__":
    unittest.main()
