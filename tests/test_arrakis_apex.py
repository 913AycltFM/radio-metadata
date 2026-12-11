import json
import tempfile
import unittest
from pathlib import Path

import httpx

from app.main import InputCreate, input_payload, read_station


class ArrakisApexInputTests(unittest.IsolatedAsyncioTestCase):
    def test_apex_profile_uses_documented_arrakis_format4_xml(self):
        item = InputCreate(
            name="Arrakis APEX",
            input_type="arrakis_apex",
            vendor_transport="http",
            file_path="/mnt/arrakis/Format 4.xml",
            file_format="json",
            field_mapping={"title": "wrong/path"},
        )
        saved = input_payload(item)
        config = json.loads(saved["input_config"])
        self.assertEqual(saved["input_type"], "arrakis_apex")
        self.assertEqual(saved["base_url"], "/mnt/arrakis/Format 4.xml")
        self.assertEqual(config["vendor_transport"], "file")
        self.assertEqual(config["file_format"], "xml")
        self.assertEqual(
            config["field_mapping"],
            {
                "artist": "NowPlaying/Current/Artist",
                "title": "NowPlaying/Current/Title",
                "album": "NowPlaying/Current/Album",
                "duration": "NowPlaying/Current/Duration",
                "asset_type": "NowPlaying/Current/Category",
            },
        )

    def test_apex_profile_requires_absolute_metadata_file_path(self):
        with self.assertRaises(ValueError):
            InputCreate(
                name="Arrakis APEX",
                input_type="arrakis_apex",
                file_path="Format 4.xml",
            )

    async def test_apex_reads_arrakis_format4_nowplaying_xml(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Format 4.xml"
            path.write_text(
                """<?xml version="1.0" encoding="UTF-8"?>
<NowPlaying>
  <Current>
    <AffiliateID></AffiliateID>
    <Artist><![CDATA[The Doobie Brothers]]></Artist>
    <Title><![CDATA[South City Midnight Lady]]></Title>
    <Album><![CDATA[Best of the Doobie Brothers]]></Album>
    <Duration>00:05:23</Duration>
    <Category><![CDATA[Music]]></Category>
    <RecordLabel><![CDATA[]]></RecordLabel>
    <Composer><![CDATA[]]></Composer>
  </Current>
</NowPlaying>
""",
                encoding="utf-8",
            )
            item = InputCreate(
                name="Arrakis APEX",
                input_type="arrakis_apex",
                file_path=str(path),
            )
            source = input_payload(item)
            async with httpx.AsyncClient() as client:
                result = await read_station(client, source, record_history=False)

        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["input_type"], "arrakis_apex")
        self.assertEqual(result["vendor_profile"], "arrakis_apex")
        self.assertEqual(result["vendor_transport"], "file")
        self.assertEqual(result["artist"], "The Doobie Brothers")
        self.assertEqual(result["title"], "South City Midnight Lady")
        self.assertEqual(result["album"], "Best of the Doobie Brothers")
        self.assertEqual(result["duration"], 323)
        self.assertEqual(result["asset_type"], "Music")


if __name__ == "__main__":
    unittest.main()
