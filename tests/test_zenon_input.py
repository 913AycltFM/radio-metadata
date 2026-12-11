import hashlib
import json
import unittest
from unittest.mock import AsyncMock, patch

from starlette.requests import Request

from app import main


class ZenonInputTests(unittest.IsolatedAsyncioTestCase):
    token = "zenon-test-token"

    def source(self, **overrides):
        item = {
            "id": "zenon-main",
            "name": "Zenon Main",
            "input_type": "zenon",
            "station_id": "main_fm",
            "enabled": True,
            "webhook_secret_hash": hashlib.sha256(self.token.encode()).hexdigest(),
            "input_config": json.dumps({
                "zenon_item_path": ".//Current",
                "field_mapping": {
                    "artist": "./Artist",
                    "title": "./Title",
                    "album": "./Album",
                    "duration": "./Duration",
                    "art": "./Artwork",
                    "asset_type": "./Type",
                    "dj": "./Presenter",
                    "next_title": "./NextTitle",
                },
            }),
        }
        item.update(overrides)
        return item

    def request(self, body, content_type="application/xml", token=None):
        headers = [(b"content-type", content_type.encode())]
        if token is not None:
            headers.append((b"authorization", ("Bearer " + token).encode()))
        sent = False

        async def receive():
            nonlocal sent
            if sent:
                return {"type": "http.request", "body": b"", "more_body": False}
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        scope = {
            "type": "http", "http_version": "1.1", "method": "POST",
            "scheme": "http", "path": "/api/zenon/zenon-main",
            "raw_path": b"/api/zenon/zenon-main", "query_string": b"",
            "headers": headers, "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
        }
        return Request(scope, receive)

    async def test_receives_xml_and_maps_current_item(self):
        xml = b"""<Playlist><Current><Artist>Pat Benatar</Artist><Title>We Belong</Title>
        <Album>Tropico</Album><Duration>03:25</Duration><Artwork>https://example.test/art.jpg</Artwork>
        <Type>Music</Type><Presenter>DJ Example</Presenter><NextTitle>Next Track</NextTitle>
        </Current><Upcoming><Title>Next Track</Title></Upcoming></Playlist>"""
        with patch("app.main.get_zenon_input", return_value=self.source()), patch(
            "app.main.record_now_playing", return_value=True
        ) as record, patch("app.main.dispatch_metadata", new_callable=AsyncMock) as dispatch:
            result = await main.receive_zenon_metadata("zenon-main", self.request(xml, token=self.token))
        self.assertTrue(result["accepted"])
        self.assertEqual(result["station_id"], "main_fm")
        metadata = record.call_args.args[0]
        self.assertEqual(metadata["artist"], "Pat Benatar")
        self.assertEqual(metadata["title"], "We Belong")
        self.assertEqual(metadata["album"], "Tropico")
        self.assertEqual(metadata["duration"], 205)
        self.assertEqual(metadata["next_title"], "Next Track")
        dispatch.assert_awaited_once()

    async def test_rejects_invalid_token(self):
        with patch("app.main.get_zenon_input", return_value=self.source()):
            with self.assertRaises(main.HTTPException) as error:
                await main.receive_zenon_metadata("zenon-main", self.request(b"<Playlist/>", token="wrong"))
        self.assertEqual(error.exception.status_code, 401)

    async def test_rejects_invalid_xml(self):
        with patch("app.main.get_zenon_input", return_value=self.source()):
            with self.assertRaises(main.HTTPException) as error:
                await main.receive_zenon_metadata("zenon-main", self.request(b"<Playlist>", token=self.token))
        self.assertEqual(error.exception.status_code, 422)

    async def test_rejects_xml_entity_declarations(self):
        payload = b'<!DOCTYPE Playlist [<!ENTITY track "Injected">]><Playlist><Current><Title>&track;</Title></Current></Playlist>'
        with patch("app.main.get_zenon_input", return_value=self.source()):
            with self.assertRaises(main.HTTPException) as error:
                await main.receive_zenon_metadata("zenon-main", self.request(payload, token=self.token))
        self.assertEqual(error.exception.status_code, 422)

    async def test_rejects_corrupt_stored_configuration(self):
        source = self.source(input_config="{not-json")
        with patch("app.main.get_zenon_input", return_value=source):
            with self.assertRaises(main.HTTPException) as error:
                await main.receive_zenon_metadata(
                    "zenon-main",
                    self.request(b"<Playlist><Current><Title>Track</Title></Current></Playlist>", token=self.token),
                )
        self.assertEqual(error.exception.status_code, 422)

    async def test_rejects_non_object_field_mapping(self):
        for mapping in ([], "title"):
            source = self.source(input_config=json.dumps({
                "zenon_item_path": ".//Current",
                "field_mapping": mapping,
            }))
            with self.subTest(mapping=mapping), patch("app.main.get_zenon_input", return_value=source):
                with self.assertRaises(main.HTTPException) as error:
                    await main.receive_zenon_metadata(
                        "zenon-main",
                        self.request(b"<Playlist><Current><Title>Track</Title></Current></Playlist>", token=self.token),
                    )
            self.assertEqual(error.exception.status_code, 422)
            self.assertIn("field mapping", error.exception.detail.lower())

    async def test_rejects_non_string_mapping_path(self):
        source = self.source(input_config=json.dumps({
            "zenon_item_path": ".//Current",
            "field_mapping": {"title": "./Title", "artist": ["./Artist"]},
        }))
        with patch("app.main.get_zenon_input", return_value=source):
            with self.assertRaises(main.HTTPException) as error:
                await main.receive_zenon_metadata(
                    "zenon-main",
                    self.request(b"<Playlist><Current><Title>Track</Title></Current></Playlist>", token=self.token),
                )
        self.assertEqual(error.exception.status_code, 422)
        self.assertIn("paths must be strings", error.exception.detail)

    async def test_rejects_missing_title_mapping(self):
        source = self.source(input_config=json.dumps({
            "zenon_item_path": ".//Current",
            "field_mapping": {"artist": "./Artist"},
        }))
        with patch("app.main.get_zenon_input", return_value=source):
            with self.assertRaises(main.HTTPException) as error:
                await main.receive_zenon_metadata(
                    "zenon-main",
                    self.request(b"<Playlist><Current><Artist>Artist</Artist></Current></Playlist>", token=self.token),
                )
        self.assertEqual(error.exception.status_code, 422)

    async def test_accepts_multipart_xml_field(self):
        boundary = "zenon-boundary"
        xml = "<Playlist><Current><Title>Multipart Track</Title></Current></Playlist>"
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="playlist"\r\n'
            "Content-Type: application/xml\r\n\r\n"
            f"{xml}\r\n"
            f"--{boundary}--\r\n"
        ).encode()
        request = self.request(body, content_type=f"multipart/form-data; boundary={boundary}", token=self.token)
        with patch("app.main.get_zenon_input", return_value=self.source()), patch(
            "app.main.record_now_playing", return_value=True
        ), patch("app.main.dispatch_metadata", new_callable=AsyncMock):
            result = await main.receive_zenon_metadata("zenon-main", request)
        self.assertTrue(result["accepted"])

    async def test_rejects_oversized_payload(self):
        with patch("app.main.get_zenon_input", return_value=self.source()):
            with self.assertRaises(main.HTTPException) as error:
                await main.receive_zenon_metadata("zenon-main", self.request(b"x" * 65537, token=self.token))
        self.assertEqual(error.exception.status_code, 413)

    def test_configuration_requires_station_and_title_mapping(self):
        with self.assertRaises(Exception):
            main.InputCreate(name="Zenon", input_type="zenon")
        with self.assertRaises(Exception):
            main.InputCreate(
                name="Zenon", input_type="zenon", station_id="main_fm",
                field_mapping={"artist": "./Artist"},
            )
        item = main.InputCreate(
            name="Zenon Main", input_type="zenon", station_id="main_fm",
            zenon_item_path=".//Current",
            field_mapping={"artist": "./Artist", "title": "./Title"},
        )
        self.assertEqual(item.zenon_item_path, ".//Current")


if __name__ == "__main__":
    unittest.main()
