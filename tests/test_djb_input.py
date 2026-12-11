import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from app.main import read_file_input


class DJBInputTests(unittest.TestCase):
    def _read(self, payload: str, mode: str):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ("titlegyor.txt" if mode == "titlegyor" else "nowplay.txt")
            path.write_text(payload, encoding="utf-8")
            source = {
                "id": "djb-test",
                "name": "DJB Radio Test",
                "input_type": "djb",
                "input_config": json.dumps({
                    "file_path": str(path),
                    "djb_format": mode,
                }),
            }
            return asyncio.run(read_file_input(source, record_history=False))

    def test_reads_titlegyor_artist_title_and_duration(self):
        result = self._read("The Steve Miller Band - Swingtown (3:23)\n", "titlegyor")
        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["artist"], "The Steve Miller Band")
        self.assertEqual(result["title"], "Swingtown")
        self.assertEqual(result["duration"], 203)

    def test_reads_nowplay_artist_and_title_on_separate_lines(self):
        result = self._read("The Steve Miller Band\nSwingtown\n", "nowplay")
        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["artist"], "The Steve Miller Band")
        self.assertEqual(result["title"], "Swingtown")
        self.assertIsNone(result["duration"])

    def test_rejects_nowplay_file_without_title_line(self):
        result = self._read("The Steve Miller Band\n", "nowplay")
        self.assertFalse(result["online"])
        self.assertIn("Artist on the first line", result["error"])


if __name__ == "__main__":
    unittest.main()
