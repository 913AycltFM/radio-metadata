import json
import tempfile
import unittest
from pathlib import Path

from app.main import InputCreate, input_payload, read_file_input


class NowPlaying2InputTests(unittest.IsolatedAsyncioTestCase):
    async def test_reads_documented_now_playing_json_file_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "now-playing.json"
            path.write_text(json.dumps({
                "artist": "Example Artist",
                "title": "Example Track",
                "album": "Example Album",
                "artworkUrl": "https://images.example.test/cover.jpg",
                "duration": 214,
                "genre": "Electronic",
                "bpm": 124,
                "key": "A min",
                "source": "Example DJ software",
            }))
            result = await read_file_input({
                "id": "nowplaying2-source",
                "name": "NowPlaying2",
                "input_type": "nowplaying2",
                "input_config": json.dumps({
                    "file_path": str(path),
                    "file_format": "json",
                    "field_mapping": {
                        "artist": "artist",
                        "title": "title",
                        "album": "album",
                        "art": "artworkUrl",
                        "duration": "duration",
                    },
                }),
            }, record_history=False)

        self.assertTrue(result["online"])
        self.assertEqual(result["input_type"], "nowplaying2")
        self.assertEqual(result["artist"], "Example Artist")
        self.assertEqual(result["title"], "Example Track")
        self.assertEqual(result["album"], "Example Album")
        self.assertEqual(result["art"], "https://images.example.test/cover.jpg")
        self.assertEqual(result["duration"], 214)

    def test_nowplaying2_requires_an_absolute_json_file_path(self):
        with self.assertRaises(ValueError):
            InputCreate(name="NowPlaying2", input_type="nowplaying2", file_path="now-playing.json")

    def test_nowplaying2_uses_documented_json_field_defaults(self):
        item = InputCreate(
            name="NowPlaying2",
            input_type="nowplaying2",
            file_path="/mnt/now-playing/now-playing.json",
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(config["field_mapping"]["art"], "artworkUrl")
        self.assertEqual(config["field_mapping"]["duration"], "duration")

    def test_nowplaying2_input_is_saved_as_json_file_connector(self):
        item = InputCreate(
            name="NowPlaying2",
            input_type="nowplaying2",
            file_path="/mnt/now-playing/now-playing.json",
            field_mapping={
                "artist": "artist",
                "title": "title",
                "album": "album",
                "art": "artworkUrl",
                "duration": "duration",
            },
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "/mnt/now-playing/now-playing.json")
        self.assertEqual(config["file_format"], "json")
        self.assertEqual(config["field_mapping"]["art"], "artworkUrl")


if __name__ == "__main__":
    unittest.main()
