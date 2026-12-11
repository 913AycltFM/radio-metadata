import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from app.main import read_file_input


class AxelTechDJProTests(unittest.TestCase):
    def test_reads_configured_axeltech_xml_export(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <OnAir>
          <CurrentItem>
            <Artist>Example Artist</Artist>
            <Title>Example Track</Title>
            <Album>Example Album</Album>
            <Duration>215</Duration>
          </CurrentItem>
        </OnAir>
        """
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "onair.xml"
            path.write_text(xml, encoding="utf-8")
            source = {
                "id": "axeltech-test",
                "name": "AxelTech Test",
                "input_type": "axeltech",
                "input_config": json.dumps({
                    "file_path": str(path),
                    "file_format": "xml",
                    "field_mapping": {
                        "artist": "OnAir/CurrentItem/Artist",
                        "title": "OnAir/CurrentItem/Title",
                        "album": "OnAir/CurrentItem/Album",
                        "duration": "OnAir/CurrentItem/Duration",
                    },
                }),
            }
            result = asyncio.run(read_file_input(source, record_history=False))

        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["artist"], "Example Artist")
        self.assertEqual(result["title"], "Example Track")
        self.assertEqual(result["album"], "Example Album")
        self.assertEqual(result["duration"], 215)


if __name__ == "__main__":
    unittest.main()
