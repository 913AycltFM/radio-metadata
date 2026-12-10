import unittest
from unittest.mock import patch

import httpx

from app.metadata.artwork_lookup import lookup_artwork


class ArtworkLookupTests(unittest.IsolatedAsyncioTestCase):
    async def test_lookup_returns_exact_artist_and_title_match(self):
        payload = {
            "resultCount": 2,
            "results": [
                {"artistName": "Other Artist", "trackName": "Song", "artworkUrl100": "https://is1-ssl.mzstatic.com/image/100x100bb.jpg"},
                {"artistName": "Example Artist", "trackName": "Example Song", "artworkUrl100": "https://is1-ssl.mzstatic.com/image/100x100bb.jpg"},
            ],
        }

        async def handler(request):
            self.assertEqual(request.url.host, "itunes.apple.com")
            self.assertEqual(request.url.params["entity"], "song")
            return httpx.Response(200, json=payload)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch("app.metadata.artwork_lookup.get_artwork_cache", return_value=None), patch(
            "app.metadata.artwork_lookup.save_artwork_cache"
        ) as save:
            result = await lookup_artwork({"artist": "Example Artist", "title": "Example Song", "art": ""}, client)
        await client.aclose()

        self.assertEqual(result["art"], "https://is1-ssl.mzstatic.com/image/600x600bb.jpg")
        self.assertEqual(result["artwork_source"], "iTunes Search")
        save.assert_called_once()
        self.assertTrue(save.call_args.args[0]["artwork_url"])

    async def test_song_match_normalizes_accents_and_punctuation(self):
        payload = {"results": [{
            "artistName": "Beyoncé", "trackName": "Déjà Vu",
            "artworkUrl100": "https://is1-ssl.mzstatic.com/image/100x100bb.jpg",
        }]}

        async def handler(request):
            return httpx.Response(200, json=payload)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch("app.metadata.artwork_lookup.get_artwork_cache", return_value=None), patch(
            "app.metadata.artwork_lookup.save_artwork_cache"
        ):
            result = await lookup_artwork({"artist": "Beyonce", "title": "Deja-Vu", "art": ""}, client)
        await client.aclose()
        self.assertEqual(result["art"], "https://is1-ssl.mzstatic.com/image/600x600bb.jpg")
        self.assertEqual(result["artwork_source"], "iTunes Search")

    async def test_album_fallback_is_used_when_exact_song_match_is_missing(self):
        async def handler(request):
            if request.url.params["entity"] == "song":
                return httpx.Response(200, json={"results": []})
            self.assertEqual(request.url.params["entity"], "album")
            return httpx.Response(200, json={"results": [{
                "artistName": "Example Artist",
                "collectionName": "Example Album",
                "artworkUrl100": "https://is2-ssl.mzstatic.com/image/100x100bb.jpg",
            }]})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch("app.metadata.artwork_lookup.get_artwork_cache", return_value=None), patch(
            "app.metadata.artwork_lookup.save_artwork_cache"
        ) as save:
            result = await lookup_artwork({
                "artist": "Example Artist", "title": "Unlisted Track",
                "album": "Example Album", "art": "",
            }, client)
        await client.aclose()
        self.assertEqual(result["art"], "https://is2-ssl.mzstatic.com/image/600x600bb.jpg")
        self.assertEqual(result["artwork_source"], "iTunes Album Search")
        self.assertEqual(save.call_args.args[0]["source"], "iTunes Album Search")

    async def test_deezer_is_used_when_itunes_has_no_exact_match(self):
        async def handler(request):
            if request.url.host == "itunes.apple.com":
                return httpx.Response(200, json={"results": []})
            self.assertEqual(request.url.host, "api.deezer.com")
            return httpx.Response(200, json={"data": [{
                "title": "Example Song",
                "artist": {"name": "Example Artist"},
                "album": {"cover_xl": "https://cdn-images.dzcdn.net/images/cover/example/1000x1000-000000-80-0-0.jpg"},
            }]})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch("app.metadata.artwork_lookup.get_artwork_cache", return_value=None), patch(
            "app.metadata.artwork_lookup.save_artwork_cache"
        ) as save:
            result = await lookup_artwork({"artist": "Example Artist", "title": "Example Song", "art": ""}, client)
        await client.aclose()
        self.assertEqual(result["art"], "https://cdn-images.dzcdn.net/images/cover/example/1000x1000-000000-80-0-0.jpg")
        self.assertEqual(result["artwork_source"], "Deezer Search")
        self.assertEqual(save.call_args.args[0]["source"], "Deezer Search")

    async def test_provider_priority_can_put_deezer_first(self):
        requested = []

        async def handler(request):
            requested.append(request.url.host)
            if request.url.host == "api.deezer.com":
                return httpx.Response(200, json={"data": [{
                    "title": "Example Song",
                    "artist": {"name": "Example Artist"},
                    "album": {"cover_xl": "https://cdn-images.dzcdn.net/images/cover/example/1000x1000-000000-80-0-0.jpg"},
                }]})
            return httpx.Response(200, json={"results": []})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch("app.metadata.artwork_lookup.get_artwork_cache", return_value=None), patch(
            "app.metadata.artwork_lookup.save_artwork_cache"
        ):
            result = await lookup_artwork(
                {"artist": "Example Artist", "title": "Example Song", "art": ""},
                client,
                provider_order=["deezer", "itunes"],
            )
        await client.aclose()
        self.assertEqual(requested, ["api.deezer.com"])
        self.assertEqual(result["artwork_source"], "Deezer Search")

    async def test_configured_fallback_is_used_when_song_and_album_do_not_match(self):
        async def handler(request):
            return httpx.Response(200, json={"results": []})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch("app.metadata.artwork_lookup.get_artwork_cache", return_value=None), patch(
            "app.metadata.artwork_lookup.save_artwork_cache"
        ):
            result = await lookup_artwork({
                "artist": "Unknown Artist", "title": "Unknown Song", "album": "", "art": "",
            }, client, fallback_url="https://example.com/station-default.jpg")
        await client.aclose()
        self.assertEqual(result["art"], "https://example.com/station-default.jpg")
        self.assertEqual(result["artwork_source"], "Configured fallback")

    async def test_configured_fallback_is_used_for_cached_negative_result(self):
        cached = {"artwork_url": "", "expires_at": "2999-01-01T00:00:00+00:00"}
        with patch("app.metadata.artwork_lookup.get_artwork_cache", return_value=cached), patch(
            "app.metadata.artwork_lookup.save_artwork_cache"
        ):
            result = await lookup_artwork({
                "artist": "Unknown Artist", "title": "Unknown Song", "art": "",
            }, fallback_url="https://example.com/default.jpg")
        self.assertEqual(result["art"], "https://example.com/default.jpg")
        self.assertEqual(result["artwork_source"], "Configured fallback")

    async def test_invalid_fallback_url_is_ignored(self):
        async def handler(request):
            return httpx.Response(200, json={"results": []})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch("app.metadata.artwork_lookup.get_artwork_cache", return_value=None), patch(
            "app.metadata.artwork_lookup.save_artwork_cache"
        ):
            result = await lookup_artwork({
                "artist": "Unknown Artist", "title": "Unknown Song", "art": "",
            }, client, fallback_url="http://example.com/default.jpg")
        await client.aclose()
        self.assertEqual(result.get("art", ""), "")
        self.assertNotIn("artwork_source", result)

    async def test_existing_artwork_is_never_replaced(self):
        with patch("app.metadata.artwork_lookup.get_artwork_cache") as cache:
            result = await lookup_artwork({
                "artist": "Artist", "title": "Song", "art": "https://station.example/cover.jpg"
            })
        self.assertEqual(result["art"], "https://station.example/cover.jpg")
        cache.assert_not_called()

    async def test_missing_artist_or_title_skips_lookup(self):
        with patch("app.metadata.artwork_lookup.get_artwork_cache") as cache:
            result = await lookup_artwork({"artist": "", "title": "Song", "art": ""})
        self.assertEqual(result["art"], "")
        cache.assert_not_called()

    async def test_cached_negative_result_skips_network(self):
        with patch("app.metadata.artwork_lookup.get_artwork_cache", return_value={
            "artwork_url": "", "expires_at": "2999-01-01T00:00:00+00:00"
        }):
            result = await lookup_artwork({"artist": "Artist", "title": "Song", "art": ""})
        self.assertNotIn("artwork_source", result)
        self.assertEqual(result["art"], "")

    async def test_non_exact_results_are_not_used(self):
        payload = {"results": [{
            "artistName": "Example Artist", "trackName": "Example Song (Live)",
            "artworkUrl100": "https://is1-ssl.mzstatic.com/image/100x100bb.jpg",
        }]}

        async def handler(request):
            return httpx.Response(200, json=payload)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch("app.metadata.artwork_lookup.get_artwork_cache", return_value=None), patch(
            "app.metadata.artwork_lookup.save_artwork_cache"
        ) as save:
            result = await lookup_artwork({"artist": "Example Artist", "title": "Example Song", "art": ""}, client)
        await client.aclose()

        self.assertEqual(result["art"], "")
        self.assertEqual(save.call_args.args[0]["artwork_url"], "")


if __name__ == "__main__":
    unittest.main()
