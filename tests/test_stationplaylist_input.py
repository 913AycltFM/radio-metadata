import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main


STATIONPLAYLIST_XML = """<?xml version="1.0" encoding="UTF-8"?>
<StationPlaylist>
  <artist><![CDATA[The Beatles]]></artist>
  <title><![CDATA[Here Comes the Sun]]></title>
  <album><![CDATA[Abbey Road]]></album>
  <duration>185</duration>
  <starttime>12/11/2026 10:15:00 AM</starttime>
  <filename>Here Comes the Sun.mp3</filename>
  <comment>Album version</comment>
  <type>0</type>
  <category>Gold</category>
  <label>Apple</label>
  <composer>George Harrison</composer>
  <isrc>GBAYE0601696</isrc>
</StationPlaylist>
"""


class StationPlaylistInputTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "stationplaylist.xml"
        self.path.write_text(STATIONPLAYLIST_XML, encoding="utf-8")

    def source(self, mapping=None):
        return {
            "id": "spl-main",
            "name": "StationPlaylist Main",
            "input_type": "stationplaylist",
            "file_path": str(self.path),
            "base_url": str(self.path),
            "input_config": json.dumps({
                "file_path": str(self.path),
                "file_format": "xml",
                "field_mapping": mapping or {
                    "artist": "StationPlaylist/artist",
                    "title": "StationPlaylist/title",
                    "album": "StationPlaylist/album",
                    "duration": "StationPlaylist/duration",
                    "asset_type": "StationPlaylist/type",
                    "playout_id": "StationPlaylist/filename",
                },
            }),
        }

    async def test_reads_documented_stationplaylist_template_fields(self):
        with patch("app.main.record_now_playing", return_value=True) as record:
            result = await main.read_file_input(self.source())
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Here Comes the Sun")
        self.assertEqual(result["artist"], "The Beatles")
        self.assertEqual(result["album"], "Abbey Road")
        self.assertEqual(result["duration"], 185)
        self.assertEqual(result["asset_type"], "Song")
        self.assertEqual(result["playout_id"], "Here Comes the Sun.mp3")
        self.assertEqual(result["played_at_text"], "12/11/2026 10:15:00 AM")
        self.assertEqual(result["comment"], "Album version")
        self.assertEqual(result["category"], "Gold")
        self.assertEqual(result["label"], "Apple")
        self.assertEqual(result["composer"], "George Harrison")
        self.assertEqual(result["isrc"], "GBAYE0601696")
        record.assert_called_once()

    async def test_maps_custom_stationplaylist_template_paths(self):
        self.path.write_text(
            "<NowPlaying><Track><Performer>Artist</Performer>"
            "<TrackName>Custom Song</TrackName></Track></NowPlaying>",
            encoding="utf-8",
        )
        result = await main.read_file_input(self.source({
            "artist": "NowPlaying/Track/Performer",
            "title": "NowPlaying/Track/TrackName",
        }), record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Artist")
        self.assertEqual(result["title"], "Custom Song")

    async def test_rejects_missing_title(self):
        self.path.write_text("<StationPlaylist><artist>Artist</artist></StationPlaylist>", encoding="utf-8")
        result = await main.read_file_input(self.source(), record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("StationPlaylist XML Title is empty", result["error"])

    async def test_rejects_oversized_xml_without_reading_unbounded_file(self):
        self.path.write_text("<StationPlaylist>" + (" " * 262145) + "</StationPlaylist>", encoding="utf-8")
        with patch("app.main.record_now_playing") as record:
            result = await main.read_file_input(self.source())
        self.assertFalse(result["online"])
        self.assertIn("256 KiB", result["error"])
        record.assert_not_called()


if __name__ == "__main__":
    unittest.main()
