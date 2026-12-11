import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.main import InputCreate, input_payload, read_file_input


class VirtualDJInputTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "history.m3u"

    def source(self):
        return {
            "id": "virtualdj-main",
            "name": "VirtualDJ Main",
            "input_type": "virtualdj",
            "base_url": str(self.path),
            "input_config": json.dumps({"file_path": str(self.path)}),
        }

    async def test_reads_latest_history_entry_with_windows_path(self):
        self.path.write_text(
            "#EXTM3U\n"
            "C:\\Music\\Old Artist - Old Track.mp3\n"
            "#EXTINF:215,New Artist - New Track\n"
            "D:\\DJ Library\\opaque-name.mp3\n",
            encoding="utf-8",
        )
        result = await read_file_input(self.source(), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "New Artist")
        self.assertEqual(result["title"], "New Track")
        self.assertEqual(result["duration"], 215)
        self.assertEqual(result["playout_id"], "D:\\DJ Library\\opaque-name.mp3")

    async def test_uses_filename_when_extinf_label_is_missing(self):
        self.path.write_text(
            "#EXTM3U\nC:\\Music\\Filename Artist - Filename Title.mp3\n",
            encoding="utf-8",
        )
        result = await read_file_input(self.source(), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Filename Artist")
        self.assertEqual(result["title"], "Filename Title")

    async def test_uses_extinf_duration_and_ignores_non_track_comments(self):
        self.path.write_text(
            "#EXTM3U\n#PLAYLIST:VirtualDJ History\n"
            "#EXTINF:198,Tagged Artist - Tagged Title\n"
            "#EXTVLCOPT:network-caching=1000\n"
            "C:\\Music\\track.mp3\n",
            encoding="utf-8",
        )
        result = await read_file_input(self.source(), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Tagged Artist")
        self.assertEqual(result["title"], "Tagged Title")
        self.assertEqual(result["duration"], 198)

    async def test_rejects_empty_history_without_recording(self):
        self.path.write_text("#EXTM3U\n#PLAYLIST:VirtualDJ History\n", encoding="utf-8")
        with patch("app.main.record_now_playing") as record:
            result = await read_file_input(self.source())
        self.assertFalse(result["online"])
        self.assertIn("no played-track entries", result["error"])
        record.assert_not_called()

    async def test_reports_invalid_configuration_as_friendly_error(self):
        source = self.source()
        source["input_config"] = "{invalid"
        result = await read_file_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("configuration is invalid JSON", result["error"])

    async def test_rejects_non_object_configuration(self):
        source = self.source()
        source["input_config"] = "[]"
        result = await read_file_input(source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("must be a JSON object", result["error"])

    def test_virtualdj_requires_absolute_history_file_path(self):
        with self.assertRaises(ValueError):
            InputCreate(name="VirtualDJ", input_type="virtualdj", file_path="history.m3u")

    def test_virtualdj_input_saves_as_file_based_m3u(self):
        item = InputCreate(
            name="VirtualDJ Main",
            input_type="virtualdj",
            file_path="/mnt/virtualdj/History/history.m3u",
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "/mnt/virtualdj/History/history.m3u")
        self.assertEqual(config["file_path"], "/mnt/virtualdj/History/history.m3u")


if __name__ == "__main__":
    unittest.main()
