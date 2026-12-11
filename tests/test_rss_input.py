import json
import unittest

from app.main import read_rss_input


class FakeResponse:
    def __init__(self, content):
        self.content = content
        self.headers = {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    def raise_for_status(self):
        return None

    async def aiter_bytes(self):
        # Yield in chunks to exercise the streaming response reader.
        for offset in range(0, len(self.content), 4096):
            yield self.content[offset:offset + 4096]


class FakeClient:
    def __init__(self, content):
        self.response = FakeResponse(content)
        self.calls = []

    def stream(self, method, url, *, headers):
        self.calls.append((method, url, headers))
        return self.response


class RssInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_json_configuration_returns_offline_error(self):
        result = await read_rss_input(FakeClient(b"<rss/>"), {
            "id": "feed-source", "name": "Feed Source",
            "base_url": "https://example.com/feed.xml", "input_config": "{invalid",
        }, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    async def test_non_object_configuration_returns_clear_error(self):
        result = await read_rss_input(FakeClient(b"<rss/>"), {
            "id": "feed-source", "name": "Feed Source",
            "base_url": "https://example.com/feed.xml", "input_config": "[]",
        }, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    async def test_non_object_field_mapping_returns_clear_error(self):
        result = await read_rss_input(FakeClient(b"<rss><channel><item><title>Track</title></item></channel></rss>"), {
            "id": "feed-source", "name": "Feed Source",
            "base_url": "https://example.com/feed.xml",
            "input_config": json.dumps({"field_mapping": []}),
        }, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("field mapping", result["error"])

    async def _read(self, xml, mapping):
        client = FakeClient(xml)
        source = {
            "id": "feed-source", "name": "Feed Source",
            "base_url": "https://example.com/feed.xml",
            "input_config": json.dumps({"field_mapping": mapping}),
        }
        result = await read_rss_input(client, source, record_history=False)
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(client.calls[0][0], "GET")
        return result

    async def test_rss_item_maps_title_author_and_category(self):
        xml = b"""<?xml version="1.0"?><rss version="2.0"><channel><item><title>Morning Show</title><author>DJ Example</author><category>Music</category></item></channel></rss>"""
        result = await self._read(xml, {"title": "title", "artist": "author", "album": "category"})
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Morning Show")
        self.assertEqual(result["artist"], "DJ Example")
        self.assertEqual(result["album"], "Music")

    async def test_atom_feed_supports_namespaced_entries_and_feed_author(self):
        xml = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>Station Feed</title><author><name>Radio DJ</name></author><entry><title>Latest Track</title><updated>2026-12-11T10:00:00Z</updated></entry></feed>"""
        result = await self._read(xml, {"title": "title", "artist": "author"})
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Latest Track")
        self.assertEqual(result["artist"], "Radio DJ")

    async def test_atom_uses_newest_updated_entry_not_document_order(self):
        xml = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Older Track</title><updated>2026-12-10T10:00:00Z</updated></entry><entry><title>Newer Track</title><updated>2026-12-11T10:00:00Z</updated></entry></feed>"""
        result = await self._read(xml, {"title": "title"})
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Newer Track")

    async def test_rss_uses_newest_pubdate_and_dublin_core_creator(self):
        xml = b"""<rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><item><title>Older</title><pubDate>Wed, 10 Dec 2025 10:00:00 GMT</pubDate><dc:creator>Old DJ</dc:creator></item><item><title>Newer</title><pubDate>Thu, 11 Dec 2026 10:00:00 GMT</pubDate><dc:creator>Current DJ</dc:creator></item></channel></rss>"""
        result = await self._read(xml, {"title": "title", "artist": "author"})
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Newer")
        self.assertEqual(result["artist"], "Current DJ")

    async def test_rss_enclosure_url_can_map_to_artwork(self):
        xml = b"""<rss><channel><item><title>Track</title><enclosure url="https://example.com/cover.jpg" type="image/jpeg"/></item></channel></rss>"""
        result = await self._read(xml, {"title": "title", "art": "image"})
        self.assertTrue(result["online"])
        self.assertEqual(result["art"], "https://example.com/cover.jpg")

    async def test_feed_without_items_returns_clear_error(self):
        xml = b"<rss><channel><title>Empty feed</title></channel></rss>"
        result = await self._read(xml, {"title": "title"})
        self.assertFalse(result["online"])
        self.assertIn("no RSS items", result["error"])

    async def test_oversized_feed_is_rejected(self):
        xml = b"<rss><channel>" + (b" " * (262145)) + b"</channel></rss>"
        result = await self._read(xml, {"title": "title"})
        self.assertFalse(result["online"])
        self.assertIn("exceeds 256 KiB", result["error"])


if __name__ == "__main__":
    unittest.main()
