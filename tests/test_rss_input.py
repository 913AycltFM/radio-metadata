import json
import unittest
from unittest.mock import AsyncMock

from app.main import read_rss_input


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        return None


class RssInputTests(unittest.IsolatedAsyncioTestCase):
    async def test_rss_item_maps_title_and_author(self):
        xml = b"""<?xml version="1.0"?><rss version="2.0"><channel><item><title>Morning Show</title><author>DJ Example</author><category>Music</category></item></channel></rss>"""
        client = type("Client", (), {"get": AsyncMock(return_value=FakeResponse(xml))})()
        source = {
            "id": "rss-source", "name": "RSS Source", "base_url": "https://example.com/feed.xml",
            "input_config": json.dumps({"field_mapping": {"title": "title", "artist": "author", "album": "category"}}),
        }
        result = await read_rss_input(client, source, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Morning Show")
        self.assertEqual(result["artist"], "DJ Example")
        self.assertEqual(result["album"], "Music")
        client.get.assert_awaited_once()

    async def test_atom_feed_supports_namespaced_entries(self):
        xml = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Latest Track</title><author><name>Radio DJ</name></author></entry></feed>"""
        client = type("Client", (), {"get": AsyncMock(return_value=FakeResponse(xml))})()
        source = {
            "id": "atom-source", "name": "Atom Source", "base_url": "https://example.com/feed.atom",
            "input_config": json.dumps({"field_mapping": {"title": "title", "artist": "author"}}),
        }
        result = await read_rss_input(client, source, record_history=False)
        self.assertTrue(result["online"])
        self.assertEqual(result["title"], "Latest Track")
        self.assertEqual(result["artist"], "Radio DJ")

    async def test_feed_without_items_returns_clear_error(self):
        xml = b"<rss><channel><title>Empty feed</title></channel></rss>"
        client = type("Client", (), {"get": AsyncMock(return_value=FakeResponse(xml))})()
        source = {
            "id": "rss-source", "name": "RSS Source", "base_url": "https://example.com/feed.xml",
            "input_config": json.dumps({"field_mapping": {"title": "title"}}),
        }
        result = await read_rss_input(client, source, record_history=False)
        self.assertFalse(result["online"])
        self.assertIn("no RSS items", result["error"])


if __name__ == "__main__":
    unittest.main()
