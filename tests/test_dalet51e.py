import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from app.main import read_file_input


class Dalet51eTests(unittest.TestCase):
    def test_reads_dalet_xml_with_configured_current_and_next_paths(self):
        # The export's element names are user-configurable; this fixture verifies
        # that the connector honors the paths mapped from the actual onair.xml.
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <OnAir>
          <CurrentItem>
            <ArtistName>Example Artist</ArtistName>
            <SongTitle>Current Track</SongTitle>
            <Duration>215</Duration>
          </CurrentItem>
          <NextItem>
            <SongTitle>Next Track</SongTitle>
          </NextItem>
        </OnAir>
        """
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "onair.xml"
            path.write_text(xml, encoding="utf-8")
            source = {
                "id": "dalet-test",
                "name": "Dalet 5.1e Test",
                "input_type": "dalet51e",
                "input_config": json.dumps({
                    "file_path": str(path),
                    "file_format": "xml",
                    "field_mapping": {
                        "artist": "OnAir/CurrentItem/ArtistName",
                        "title": "OnAir/CurrentItem/SongTitle",
                        "duration": "OnAir/CurrentItem/Duration",
                        "next_title": "OnAir/NextItem/SongTitle",
                    },
                }),
            }
            result = asyncio.run(read_file_input(source, record_history=False))

        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["artist"], "Example Artist")
        self.assertEqual(result["title"], "Current Track")
        self.assertEqual(result["duration"], 215)
        self.assertEqual(result["next_title"], "Next Track")


if __name__ == "__main__":
    unittest.main()
