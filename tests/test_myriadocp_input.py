import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main


class MyriadOCPBillboardInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_reads_mapped_billboard_xml_and_records_metadata(self):
        xml = """<?xml version="1.0" encoding="utf-8"?>
        <NowPlaying><Artist>Example Artist</Artist><Title>Example Track</Title>
        <Album>Example Album</Album><Duration>245</Duration>
        <Artwork>https://example.com/cover.jpg</Artwork></NowPlaying>"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nowplaying.xml"
            path.write_text(xml, encoding="utf-8")
            source = {
                "id": "myriad-main", "name": "Myriad Main", "input_type": "myriadocp",
                "input_config": json.dumps({
                    "file_path": str(path), "file_format": "xml",
                    "field_mapping": {
                        "artist": "NowPlaying/Artist", "title": "NowPlaying/Title",
                        "album": "NowPlaying/Album", "duration": "NowPlaying/Duration",
                        "art": "NowPlaying/Artwork",
                    },
                }),
            }
            with patch("app.main.record_now_playing", return_value=True) as record:
                result = await main.read_station(None, source)
        self.assertTrue(result["online"], result)
        self.assertEqual(result["input_type"], "myriadocp")
        self.assertEqual(result["artist"], "Example Artist")
        self.assertEqual(result["title"], "Example Track")
        self.assertEqual(result["album"], "Example Album")
        self.assertEqual(result["duration"], 245)
        self.assertEqual(result["art"], "https://example.com/cover.jpg")
        record.assert_called_once()

    async def test_reports_missing_or_unreadable_billboard_file(self):
        source = {
            "id": "myriad-main", "name": "Myriad Main", "input_type": "myriadocp",
            "input_config": json.dumps({
                "file_path": "/path/that/does/not/exist.xml", "file_format": "xml",
                "field_mapping": {"title": "NowPlaying/Title"},
            }),
        }
        result = await main.read_station(None, source)
        self.assertFalse(result["online"])
        self.assertIn("error", result)

    async def test_create_accepts_myriadocp_and_persists_xml_configuration(self):
        with patch("app.main.list_inputs", return_value=[]), patch(
            "app.main.save_input", side_effect=lambda payload: payload
        ) as save:
            response = await main.create_input(main.InputCreate(
                name="Myriad OCP Main", input_type="myriadocp",
                file_path="/srv/myriad/Stations/NowPlaying.xml",
                field_mapping={"artist": "NowPlaying/Artist", "title": "NowPlaying/Title"},
            ))
        self.assertEqual(response["input"]["input_type"], "myriadocp")
        stored = save.call_args.args[0]
        config = json.loads(stored["input_config"])
        self.assertEqual(config["file_format"], "xml")
        self.assertEqual(config["file_path"], "/srv/myriad/Stations/NowPlaying.xml")


if __name__ == "__main__":
    unittest.main()
