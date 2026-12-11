import json
import tempfile
import unittest
from pathlib import Path

import httpx

from app.main import InputCreate, input_payload, read_file_input, read_station


class VendorProfileTests(unittest.IsolatedAsyncioTestCase):
    def test_all_six_vendor_profiles_are_supported_connector_types(self):
        profiles = (
            "arrakis_apex",
            "dalet_galaxy",
            "genesys",
            "iautomate_radio",
            "live365",
            "radio_cloud",
        )
        for profile in profiles:
            with self.subTest(profile=profile):
                item = InputCreate(
                    name=profile,
                    input_type=profile,
                    vendor_transport="file",
                    file_path=f"/mnt/vendor/{profile}.json",
                    file_format="json",
                    field_mapping={"artist": "artist", "title": "title"},
                )
                saved = input_payload(item)
                config = json.loads(saved["input_config"])
                self.assertEqual(saved["input_type"], profile)
                self.assertEqual(config["vendor_profile"], profile)
                self.assertEqual(config["vendor_transport"], "file")

    def test_legacy_vendor_profile_input_remains_supported(self):
        item = InputCreate(
            name="Legacy Radio.Cloud profile",
            input_type="vendor_profile",
            vendor_profile="radio_cloud",
            vendor_transport="file",
            file_path="/mnt/radiocloud/nowplaying.json",
            field_mapping={"title": "title"},
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["input_type"], "vendor_profile")
        self.assertEqual(config["vendor_profile"], "radio_cloud")

    def test_arrakis_profile_can_be_saved_as_configurable_xml_file(self):
        item = InputCreate(
            name="Arrakis APEX",
            input_type="vendor_profile",
            vendor_profile="arrakis_apex",
            vendor_transport="file",
            file_path="/mnt/arrakis/now-playing.xml",
            file_format="xml",
            field_mapping={"artist": "Current/Artist", "title": "Current/Title"},
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "/mnt/arrakis/now-playing.xml")
        self.assertEqual(config["vendor_profile"], "arrakis_apex")
        self.assertEqual(config["vendor_transport"], "file")
        self.assertEqual(config["field_mapping"]["title"], "Current/Title")

    def test_http_profile_requires_http_url_and_preserves_auth(self):
        item = InputCreate(
            name="Dalet Galaxy",
            input_type="vendor_profile",
            vendor_profile="dalet_galaxy",
            vendor_transport="http",
            base_url="https://galaxy.example.invalid/api/now-playing",
            auth_type="bearer",
            auth_token="test-token",
            response_format="json",
            field_mapping={"title": "current.title"},
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "https://galaxy.example.invalid/api/now-playing")
        self.assertEqual(config["auth_type"], "bearer")
        self.assertEqual(config["auth_token"], "test-token")

    def test_tcp_profile_requires_host_and_port(self):
        item = InputCreate(
            name="Genesys",
            input_type="vendor_profile",
            vendor_profile="genesys",
            vendor_transport="tcp",
            tcp_host="192.0.2.10",
            tcp_port=4100,
            field_mapping={"title": "title"},
        )
        payload = input_payload(item)
        config = json.loads(payload["input_config"])
        self.assertEqual(payload["base_url"], "tcp://192.0.2.10:4100")
        self.assertEqual(config["tcp_host"], "192.0.2.10")
        self.assertEqual(config["tcp_port"], 4100)

    async def test_vendor_profile_dispatches_file_transport_through_station_reader(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "vendor.json"
            path.write_text(json.dumps({"now_playing": {"artist": "Profile Artist", "title": "Profile Track"}}))
            source = {
                "id": "vendor-dispatch",
                "name": "Live365 profile",
                "input_type": "vendor_profile",
                "base_url": str(path),
                "input_config": json.dumps({
                    "vendor_profile": "live365",
                    "vendor_transport": "file",
                    "file_path": str(path),
                    "file_format": "json",
                    "field_mapping": {"artist": "now_playing.artist", "title": "now_playing.title"},
                }),
            }
            async with httpx.AsyncClient() as client:
                result = await read_station(client, source, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["input_type"], "live365")
        self.assertEqual(result["vendor_profile"], "live365")
        self.assertEqual(result["artist"], "Profile Artist")
        self.assertEqual(result["title"], "Profile Track")

    def test_vendor_profile_requires_a_title_mapping(self):
        with self.assertRaises(ValueError):
            InputCreate(
                name="Radio.Cloud",
                input_type="vendor_profile",
                vendor_profile="radio_cloud",
                vendor_transport="file",
                file_path="/mnt/radiocloud/nowplaying.json",
                field_mapping={"artist": "artist"},
            )

    async def test_vendor_file_transport_reads_configured_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "vendor.xml"
            path.write_text(
                "<NowPlaying><Current><Performer>Test Artist</Performer>"
                "<Track>Test Title</Track></Current></NowPlaying>",
                encoding="utf-8",
            )
            result = await read_file_input(
                {
                    "id": "vendor-test",
                    "name": "Vendor Profile Test",
                    "input_type": "file",
                    "input_config": json.dumps(
                        {
                            "file_path": str(path),
                            "file_format": "xml",
                            "field_mapping": {
                                "artist": "NowPlaying/Current/Performer",
                                "title": "NowPlaying/Current/Track",
                            },
                        }
                    ),
                },
                record_history=False,
            )
        self.assertTrue(result["online"])
        self.assertEqual(result["artist"], "Test Artist")
        self.assertEqual(result["title"], "Test Title")


if __name__ == "__main__":
    unittest.main()
