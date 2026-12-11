import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from app.main import read_file_input


class IMediaTouchInputTests(unittest.TestCase):
    def test_reads_current_and_next_items_from_documented_playlist_xml(self):
        xml = '''<?xml version="1.0" encoding="ISO-8859-1"?>
        <PlayList>
          <Entry Event="00" Type="Playing" Category="MUS" Id="2587"
            Title="Current Track" Artist="Current Artist" Album="Current Album"
            Duration="58000" StartTime="Thu Feb 14 10:02:13 2008" />
          <Entry Event="01" Type="Not Played" Category="MUS" Id="2588"
            Title="Next Track" Artist="Next Artist" Duration="181000" />
        </PlayList>'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playlist.xml"
            path.write_text(xml, encoding="utf-8")
            source = {
                "id": "imediatech-test",
                "name": "iMediaTouch Test",
                "input_type": "imediatech",
                "input_config": json.dumps({"file_path": str(path), "file_format": "xml"}),
            }
            result = asyncio.run(read_file_input(source, record_history=False))

        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["artist"], "Current Artist")
        self.assertEqual(result["title"], "Current Track")
        self.assertEqual(result["album"], "Current Album")
        self.assertEqual(result["asset_type"], "MUS")
        self.assertEqual(result["duration"], 58)
        self.assertEqual(result["next_title"], "Next Track")

    def test_reads_element_values_when_export_uses_child_elements(self):
        xml = '''<PlayList><Entry Type="Playing"><Artist>Artist</Artist>
        <Title>Song</Title><Duration>90000</Duration></Entry></PlayList>'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playlist.xml"
            path.write_text(xml, encoding="utf-8")
            source = {
                "id": "imediatech-child-test",
                "name": "iMediaTouch Child Element Test",
                "input_type": "imediatech",
                "input_config": json.dumps({"file_path": str(path), "file_format": "xml"}),
            }
            result = asyncio.run(read_file_input(source, record_history=False))

        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["artist"], "Artist")
        self.assertEqual(result["title"], "Song")
        self.assertEqual(result["duration"], 90)

    def test_reports_playlist_without_current_entry(self):
        xml = '<PlayList><Entry Type="Not Played" Title="Upcoming" /><Entry Type="Not Played" Title="Later" /></PlayList>'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playlist.xml"
            path.write_text(xml, encoding="utf-8")
            source = {
                "id": "imediatech-no-current-test",
                "name": "iMediaTouch No Current Test",
                "input_type": "imediatech",
                "input_config": json.dumps({"file_path": str(path), "file_format": "xml"}),
            }
            result = asyncio.run(read_file_input(source, record_history=False))

        self.assertFalse(result["online"])
        self.assertIn("no entry marked as currently Playing", result["error"])


if __name__ == "__main__":
    unittest.main()
