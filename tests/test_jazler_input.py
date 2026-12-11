import asyncio
import tempfile
import unittest
from pathlib import Path

from app.main import read_file_input


class JazlerInputTests(unittest.TestCase):
    def _read(self, xml: str) -> dict:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "NowOnAir.xml"
            path.write_text(xml, encoding="utf-8")
            source = {
                "id": "jazler-test",
                "name": "Jazler test",
                "input_type": "jazler",
                "base_url": str(path),
                "input_config": __import__("json").dumps({"file_path": str(path), "file_format": "xml"}),
            }
            return asyncio.run(read_file_input(source, record_history=False))

    def test_reads_current_song_attributes_and_runtime(self):
        result = self._read(
            '<?xml version="1.0" encoding="utf-8"?>'
            '<Schedule System="Jazler"><Event status="happening" '
            'startTime="09:15:30" eventType="song">'
            '<Announcement Display=""/>'
            '<Song title="Believe"><Artist name="Cher"/>'
            '<Album title="Believe"/>'
            '<Media runTime="03:34"/><Expire Time="09:19:03"/>'
            '</Song></Event></Schedule>'
        )
        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["artist"], "Cher")
        self.assertEqual(result["title"], "Believe")
        self.assertEqual(result["album"], "Believe")
        self.assertEqual(result["duration"], 214)
        self.assertEqual(result["asset_type"], "song")

    def test_prefers_happening_event_when_history_is_present(self):
        result = self._read(
            '<Schedule System="Jazler">'
            '<Event status="played" eventType="song"><Song title="Earlier">'
            '<Artist name="Past Artist"/></Song></Event>'
            '<Event status="happening" eventType="song"><Song title="Current">'
            '<Artist name="Current Artist"><Media runTime="265.186"/></Artist>'
            '</Song></Event></Schedule>'
        )
        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["title"], "Current")
        self.assertEqual(result["artist"], "Current Artist")
        self.assertEqual(result["duration"], 265)

    def test_rejects_event_without_song(self):
        result = self._read('<Schedule System="Jazler"><Event status="happening"/></Schedule>')
        self.assertFalse(result["online"])
        self.assertIn("Song element", result["error"])


if __name__ == "__main__":
    unittest.main()
