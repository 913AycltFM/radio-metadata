import json
import tempfile
import unittest
from pathlib import Path

from app.main import read_file_input


class FileInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_reads_json_file_and_maps_nested_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "now-playing.json"
            path.write_text(json.dumps({"now_playing": {"artist": "File Artist", "title": "File Track"}}))
            result = await read_file_input({
                "id": "file-source", "name": "File Source",
                "input_config": json.dumps({
                    "file_path": str(path),
                    "field_mapping": {"artist": "now_playing.artist", "title": "now_playing.title"},
                }),
            }, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "File Artist")
        self.assertEqual(result["title"], "File Track")

    async def test_missing_file_returns_error(self):
        result = await read_file_input({
            "id": "file-source", "name": "File Source",
            "input_config": json.dumps({
                "file_path": "/definitely/not/a/real/metadata-file.json",
                "field_mapping": {"title": "title"},
            }),
        }, record_history=False)
        self.assertFalse(result["online"])
        self.assertTrue(result.get("error"))


if __name__ == "__main__":
    unittest.main()
