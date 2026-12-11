import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app import main
from app.main import parse_audiovault_event


class AudioVaultParserTests(unittest.TestCase):
    def test_audio_vault_92_field_names(self):
        parsed = parse_audiovault_event(
            "CutID=12345; Type=MUS; ArtistName=AC-DC; SongTitle=Back In Black; Duration=03:58;"
        )
        self.assertEqual(parsed["artist"], "AC-DC")
        self.assertEqual(parsed["title"], "Back In Black")
        self.assertEqual(parsed["duration"], 238)
        self.assertEqual(parsed["asset_type"], "MUS")
        self.assertEqual(parsed["cut_id"], "12345")

    def test_audio_vault_10_field_names(self):
        parsed = parse_audiovault_event(
            "Name=12345; Category=MUS; Artist=AC-DC; Title=Back In Black; Duration=00:03:58;"
        )
        self.assertEqual(parsed["artist"], "AC-DC")
        self.assertEqual(parsed["title"], "Back In Black")
        self.assertEqual(parsed["duration"], 238)
        self.assertEqual(parsed["asset_type"], "MUS")
        self.assertEqual(parsed["cut_id"], "12345")

    def test_rejects_event_without_title(self):
        with self.assertRaisesRegex(ValueError, "SongTitle or Title"):
            parse_audiovault_event("Artist=Example Artist; Duration=00:03:00;")


class AudioVaultFeedTests(unittest.IsolatedAsyncioTestCase):
    async def test_process_event_records_and_dispatches_current_metadata(self):
        source = {
            "id": "av-main",
            "name": "AudioVault Main",
            "station_id": "main_fm",
            "input_type": "audiovault",
        }
        with patch("app.main.record_now_playing", return_value=True) as record, patch(
            "app.main.dispatch_metadata", new_callable=AsyncMock
        ) as dispatch:
            result = await main.process_audiovault_event(
                source,
                "CutID=987; Type=MUS; ArtistName=Test Artist; SongTitle=Test Track; Duration=03:00;",
            )

        self.assertTrue(result)
        record.assert_called_once()
        dispatch.assert_awaited_once()
        metadata = dispatch.await_args.args[0]
        self.assertEqual(metadata["station_id"], "main_fm")
        self.assertEqual(metadata["artist"], "Test Artist")
        self.assertEqual(metadata["title"], "Test Track")
        self.assertEqual(metadata["duration"], 180)
        self.assertEqual(metadata["asset_type"], "MUS")
        self.assertEqual(metadata["cut_id"], "987")
        self.assertTrue(metadata["online"])

    async def test_tcp_worker_extracts_currentevent_frames_for_both_versions(self):
        cases = (
            ("10+", b"+CurrentEvent=Artist=Frame Artist; Title=Frame Track; Duration=00:02:00;-\\r\\n", "Artist=Frame Artist; Title=Frame Track; Duration=00:02:00;"),
            ("9.2", b"+CurrentEvent:ArtistName=Legacy Artist; SongTitle=Legacy Track; Duration=02:00;-\\n\\r", "ArtistName=Legacy Artist; SongTitle=Legacy Track; Duration=02:00;"),
        )

        class FakeReader:
            def __init__(self, payload):
                self.payload = payload
                self.sent = False

            async def read(self, _size):
                if not self.sent:
                    self.sent = True
                    return self.payload
                await asyncio.Future()

        class FakeWriter:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

            async def wait_closed(self):
                return None

        for version, frame, expected_payload in cases:
            with self.subTest(version=version):
                writer = FakeWriter()
                source = {
                    "id": f"av-{version}",
                    "name": "AudioVault Test",
                    "input_config": json.dumps({
                        "audiovault_host": "127.0.0.1",
                        "audiovault_port": 4321,
                        "audiovault_version": version,
                    }),
                }
                process = AsyncMock()
                with patch("app.main.asyncio.open_connection", new=AsyncMock(return_value=(FakeReader(frame), writer))), patch(
                    "app.main.process_audiovault_event", new=process
                ):
                    task = asyncio.create_task(main._audiovault_feed_worker(source))
                    for _ in range(20):
                        if process.await_count:
                            break
                        await asyncio.sleep(0)
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task

                process.assert_awaited_once_with(source, expected_payload)
                self.assertTrue(writer.closed)


if __name__ == "__main__":
    unittest.main()
