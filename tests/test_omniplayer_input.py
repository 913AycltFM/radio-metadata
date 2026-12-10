import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main


class OmniPlayerXMLInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_reads_configured_omniplayer_now_playing_xml(self):
        xml = """<?xml version="1.0" encoding="utf-8"?>
        <NowPlaying xmlns="urn:omniplayer:nowplaying">
          <Track><Artist>Omni Artist</Artist><Title>Omni Track</Title>
          <Album>Omni Album</Album><Duration>198</Duration>
          <Artwork>https://example.com/omni-cover.jpg</Artwork></Track>
        </NowPlaying>"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "omniplayer-now-playing.xml"
            path.write_text(xml, encoding="utf-8")
            source = {
                "id": "omni-main", "name": "OmniPlayer Main", "input_type": "omniplayer",
                "input_config": json.dumps({
                    "file_path": str(path), "file_format": "xml",
                    "field_mapping": {
                        "artist": "NowPlaying/Track/Artist",
                        "title": "NowPlaying/Track/Title",
                        "album": "NowPlaying/Track/Album",
                        "duration": "NowPlaying/Track/Duration",
                        "art": "NowPlaying/Track/Artwork",
                    },
                }),
            }
            with patch("app.main.record_now_playing", return_value=True) as record:
                result = await main.read_station(None, source)
        self.assertTrue(result["online"], result)
        self.assertEqual(result["input_type"], "omniplayer")
        self.assertEqual(result["artist"], "Omni Artist")
        self.assertEqual(result["title"], "Omni Track")
        self.assertEqual(result["album"], "Omni Album")
        self.assertEqual(result["duration"], 198)
        self.assertEqual(result["art"], "https://example.com/omni-cover.jpg")
        record.assert_called_once()

    async def test_missing_omniplayer_xml_file_reports_error(self):
        source = {
            "id": "omni-main", "name": "OmniPlayer Main", "input_type": "omniplayer",
            "input_config": json.dumps({
                "file_path": "/path/that/does/not/exist.xml", "file_format": "xml",
                "field_mapping": {"title": "NowPlaying/Title"},
            }),
        }
        result = await main.read_station(None, source)
        self.assertFalse(result["online"])
        self.assertIn("error", result)

    async def test_create_saves_omniplayer_as_xml_with_custom_mapping(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            response = await main.create_input(main.InputCreate(
                name="OmniPlayer Main", input_type="omniplayer",
                file_path="/srv/omniplayer/NowPlaying.xml",
                field_mapping={"artist": "OnAir/Artist", "title": "OnAir/Title"},
            ))
        self.assertEqual(response["input"]["input_type"], "omniplayer")
        stored = save.call_args.args[0]
        config = json.loads(stored["input_config"])
        self.assertEqual(config["file_format"], "xml")
        self.assertEqual(config["file_path"], "/srv/omniplayer/NowPlaying.xml")
        self.assertEqual(config["field_mapping"]["title"], "OnAir/Title")

    def test_omniplayer_requires_absolute_xml_file_path_and_title_mapping(self):
        with self.assertRaises(Exception):
            main.InputCreate(
                name="OmniPlayer", input_type="omniplayer",
                file_path="NowPlaying.xml", field_mapping={"title": "Title"},
            )
        with self.assertRaises(Exception):
            main.InputCreate(
                name="OmniPlayer", input_type="omniplayer",
                file_path="/srv/NowPlaying.xml", field_mapping={"artist": "Artist"},
            )


if __name__ == "__main__":
    unittest.main()
