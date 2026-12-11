import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from app.main import read_file_input


class EncoDadInputTests(unittest.TestCase):
    def test_reads_dad_playback_state_xml_using_configured_paths(self):
        # The DAD Playback State DCL exports XML, but its complete element
        # hierarchy is not specified in the public setup guide. This fixture
        # verifies configurable paths against a representative mapped document.
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <PlaybackState>
          <Current>
            <Cut>1042</Cut>
            <Title>Current Track</Title>
            <Artist>Example Artist</Artist>
            <Album>First Light</Album>
            <Length>222</Length>
            <Group>Music</Group>
          </Current>
          <Next>
            <Title>Next Track</Title>
          </Next>
        </PlaybackState>
        """
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "DAD.XML"
            path.write_text(xml, encoding="utf-8")
            source = {
                "id": "enco-dad-test",
                "name": "ENCO DAD Test",
                "input_type": "encodad",
                "input_config": json.dumps({
                    "file_path": str(path),
                    "file_format": "xml",
                    "field_mapping": {
                        "title": "PlaybackState/Current/Title",
                        "artist": "PlaybackState/Current/Artist",
                        "album": "PlaybackState/Current/Album",
                        "duration": "PlaybackState/Current/Length",
                        "asset_type": "PlaybackState/Current/Group",
                        "next_title": "PlaybackState/Next/Title",
                    },
                }),
            }
            result = asyncio.run(read_file_input(source, record_history=False))

        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["title"], "Current Track")
        self.assertEqual(result["artist"], "Example Artist")
        self.assertEqual(result["album"], "First Light")
        self.assertEqual(result["duration"], 222)
        self.assertEqual(result["asset_type"], "Music")
        self.assertEqual(result["next_title"], "Next Track")


if __name__ == "__main__":
    unittest.main()
