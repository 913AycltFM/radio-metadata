import json
import tempfile
import unittest
from pathlib import Path

from app.main import InputCreate, input_payload, read_file_input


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

    async def test_rejects_invalid_field_mapping_shapes(self):
        for mapping in ([], {"artist": ["artist"], "title": "title"}, {"artist": "artist"}):
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "now-playing.json"
                path.write_text(json.dumps({"artist": "Artist", "title": "Track"}))
                result = await read_file_input({
                    "id": "file-source", "name": "File Source",
                    "input_config": json.dumps({
                        "file_path": str(path), "file_format": "json",
                        "field_mapping": mapping,
                    }),
                }, record_history=False)
            self.assertFalse(result["online"])
            self.assertIn("field mapping", result["error"].lower())

    async def test_reads_stationplaylist_style_xml_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "now-playing.xml"
            path.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<nowplaying>
  <artist>XML Artist</artist>
  <title>XML Track</title>
  <album>XML Album</album>
  <duration>215</duration>
</nowplaying>""")
            result = await read_file_input({
                "id": "spl-source", "name": "StationPlaylist Studio",
                "input_config": json.dumps({
                    "file_path": str(path), "file_format": "xml",
                    "field_mapping": {
                        "artist": "artist", "title": "title",
                        "album": "album", "duration": "duration",
                    },
                }),
            }, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "XML Artist")
        self.assertEqual(result["title"], "XML Track")
        self.assertEqual(result["album"], "XML Album")
        self.assertEqual(result["duration"], 215)

    async def test_stationplaylist_connector_reads_namespaced_xml(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stationplaylist.xml"
            path.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<nowplaying xmlns="urn:stationplaylist:test">
  <artist>Studio Artist</artist>
  <title>Studio Track</title>
  <duration>187</duration>
</nowplaying>""")
            source = {
                "id": "stationplaylist-source", "name": "StationPlaylist Studio",
                "input_type": "stationplaylist",
                "input_config": json.dumps({
                    "file_path": str(path), "file_format": "xml",
                    "field_mapping": {
                        "artist": "nowplaying/artist",
                        "title": "nowplaying/title",
                        "duration": "nowplaying/duration",
                    },
                }),
            }
            result = await read_file_input(source, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["input_type"], "stationplaylist")
        self.assertEqual(result["artist"], "Studio Artist")
        self.assertEqual(result["title"], "Studio Track")
        self.assertEqual(result["duration"], 187)

    def test_stationplaylist_input_is_saved_as_xml_file_connector(self):
        item = InputCreate(
            name="StationPlaylist Studio",
            input_type="stationplaylist",
            file_path="/var/lib/radio-metadata/stationplaylist.xml",
            field_mapping={
                "artist": "nowplaying/artist",
                "title": "nowplaying/title",
                "duration": "nowplaying/duration",
            },
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "/var/lib/radio-metadata/stationplaylist.xml")
        self.assertEqual(config["file_format"], "xml")
        self.assertEqual(config["field_mapping"]["title"], "nowplaying/title")

    async def test_invalid_xml_returns_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.xml"
            path.write_text("<nowplaying><title>unfinished")
            result = await read_file_input({
                "id": "xml-source", "name": "Broken XML",
                "input_config": json.dumps({
                    "file_path": str(path), "file_format": "xml",
                    "field_mapping": {"title": "title"},
                }),
            }, record_history=False)
        self.assertFalse(result["online"])
        self.assertTrue(result.get("error"))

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


    async def test_aeron_studio_xml_connector_reads_exchangeformat_export(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "MetaRadio.xml"
            path.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<ExchangeFormat>
  <TrackInfoLast Title="Previous Track" Artist="Previous Artist" TrackLength="03:10"/>
  <TrackInfo Title="Aeron Track" Artist="Aeron Artist" TrackLength="03:34" AudioID="AERON-42"/>
  <TrackInfoNext Title="Next Aeron Track" Artist="Next Artist" TrackLength="04:01"/>
</ExchangeFormat>""")
            result = await read_file_input({
                "id": "aeron-source", "name": "Aeron Studio", "input_type": "aeron",
                "input_config": json.dumps({
                    "file_path": str(path), "file_format": "xml",
                     "field_mapping": {},
                }),
            }, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["input_type"], "aeron")
        self.assertEqual(result["artist"], "Aeron Artist")
        self.assertEqual(result["title"], "Aeron Track")
        self.assertEqual(result["duration"], 214)
        self.assertEqual(result["next_title"], "Next Aeron Track")
        self.assertEqual(result["playout_id"], "AERON-42")

    async def test_aeron_studio_xml_reads_namespace_and_child_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "aeron.xml"
            path.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<a:ExchangeFormat xmlns:a="urn:aeron">
  <a:TrackInfo><a:Title>Namespaced Track</a:Title><a:Artist>Namespaced Artist</a:Artist><a:TrackLength>01:02:03</a:TrackLength></a:TrackInfo>
</a:ExchangeFormat>""")
            result = await read_file_input({
                "id": "aeron-source", "name": "AerOn Studio", "input_type": "aeron",
                "input_config": json.dumps({"file_path": str(path), "file_format": "xml"}),
            }, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Namespaced Track")
        self.assertEqual(result["artist"], "Namespaced Artist")
        self.assertEqual(result["duration"], 3723)

    async def test_aeron_studio_xml_rejects_missing_active_track_title(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "aeron.xml"
            path.write_text("<ExchangeFormat><TrackInfo Artist='Artist only'/></ExchangeFormat>")
            result = await read_file_input({
                "id": "aeron-source", "name": "AerOn Studio", "input_type": "aeron",
                "input_config": json.dumps({"file_path": str(path), "file_format": "xml"}),
            }, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("does not contain a Title", result["error"])

    async def test_virtualdj_reads_latest_m3u_history_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.m3u"
            path.write_text("""#EXTM3U
#TIME:12:00
C:/Music/Old Artist - Old Track.mp3
#TIME:12:04
C:/Music/New Artist - New Track.mp3
""")
            result = await read_file_input({
                "id": "virtualdj-source", "name": "VirtualDJ", "input_type": "virtualdj",
                "input_config": json.dumps({"file_path": str(path)}),
            }, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "New Artist")
        self.assertEqual(result["title"], "New Track")
        self.assertEqual(result["playout_id"], "C:/Music/New Artist - New Track.mp3")

    async def test_virtualdj_prefers_extinf_track_label(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.m3u"
            path.write_text("""#EXTM3U
#EXTINF:210,Tag Artist - Tag Title
C:/Music/opaque-filename.mp3
""")
            result = await read_file_input({
                "id": "virtualdj-source", "name": "VirtualDJ", "input_type": "virtualdj",
                "input_config": json.dumps({"file_path": str(path)}),
            }, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Tag Artist")
        self.assertEqual(result["title"], "Tag Title")

    async def test_virtualdj_rejects_empty_history(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.m3u"
            path.write_text("#EXTM3U\\n# VirtualDJ history\\n")
            result = await read_file_input({
                "id": "virtualdj-source", "name": "VirtualDJ", "input_type": "virtualdj",
                "input_config": json.dumps({"file_path": str(path)}),
            }, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("no played-track entries", result["error"])

    def test_virtualdj_requires_absolute_history_path(self):
        with self.assertRaises(ValueError):
            InputCreate(name="VirtualDJ", input_type="virtualdj", file_path="history.m3u")

    def test_aeron_studio_input_is_saved_as_xml_file_connector(self):
        item = InputCreate(
            name="Aeron Studio",
            input_type="aeron",
            file_path="/mnt/aeron/Export/Target/MetaRadio.xml",
            field_mapping={},
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "/mnt/aeron/Export/Target/MetaRadio.xml")
        self.assertEqual(config["file_format"], "xml")

    async def test_axeltech_dj_pro_xml_file_uses_configured_field_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "onair.xml"
            path.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<OnAir>
  <CurrentItem>
    <Artist>AxelTech Artist</Artist>
    <Title>AxelTech Track</Title>
    <Album>AxelTech Album</Album>
    <Duration>03:45</Duration>
  </CurrentItem>
  <NextItems><Item><Title>Next Track</Title></Item></NextItems>
</OnAir>""")
            result = await read_file_input({
                "id": "axeltech-source", "name": "AxelTech DJ Pro",
                "input_type": "axeltech",
                "input_config": json.dumps({
                    "file_path": str(path), "file_format": "xml",
                    "field_mapping": {
                        "artist": "CurrentItem/Artist",
                        "title": "CurrentItem/Title",
                        "album": "CurrentItem/Album",
                        "duration": "CurrentItem/Duration",
                    },
                }),
            }, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["input_type"], "axeltech")
        self.assertEqual(result["artist"], "AxelTech Artist")
        self.assertEqual(result["title"], "AxelTech Track")
        self.assertEqual(result["album"], "AxelTech Album")
        self.assertEqual(result["duration"], 225)

    def test_axeltech_dj_pro_input_is_saved_as_xml_file_connector(self):
        item = InputCreate(
            name="AxelTech DJ Pro",
            input_type="axeltech",
            file_path="/mnt/axeltech/OnAir.xml",
            file_format="xml",
            field_mapping={
                "artist": "CurrentItem/Artist",
                "title": "CurrentItem/Title",
            },
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "/mnt/axeltech/OnAir.xml")
        self.assertEqual(config["file_format"], "xml")
        self.assertEqual(config["field_mapping"]["title"], "CurrentItem/Title")


if __name__ == "__main__":
    unittest.main()
