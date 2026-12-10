from __future__ import annotations

import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.database import get_artwork_cache, save_artwork_cache


ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
DEEZER_SEARCH_URL = "https://api.deezer.com/search/track"
LOOKUP_TIMEOUT_SECONDS = 6.0
POSITIVE_CACHE_DAYS = 180
NEGATIVE_CACHE_HOURS = 24


def _normalize(value: Any) -> str:
    """Normalize Unicode accents, case, punctuation, and whitespace for strict matching."""
    decomposed = unicodedata.normalize("NFKD", str(value or "").casefold())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join("".join(char if char.isalnum() else " " for char in plain).split())


def _key(artist: str, title: str, album: str = "") -> str:
    return "|".join((_normalize(artist), _normalize(title), _normalize(album)))


def _best_match(results: list[dict[str, Any]], artist: str, title: str) -> dict[str, Any] | None:
    wanted_artist, wanted_title = _normalize(artist), _normalize(title)
    for item in results:
        if (
            _normalize(item.get("artistName")) == wanted_artist
            and _normalize(item.get("trackName")) == wanted_title
        ):
            return item
    return None


def _best_album_match(results: list[dict[str, Any]], artist: str, album: str) -> dict[str, Any] | None:
    wanted_artist, wanted_album = _normalize(artist), _normalize(album)
    for item in results:
        if (
            _normalize(item.get("artistName")) == wanted_artist
            and _normalize(item.get("collectionName")) == wanted_album
        ):
            return item
    return None


def _large_artwork_url(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme != "https" or parsed.hostname not in {
        "is1-ssl.mzstatic.com", "is2-ssl.mzstatic.com", "is3-ssl.mzstatic.com",
        "is4-ssl.mzstatic.com", "is5-ssl.mzstatic.com",
    }:
        return value
    return value.replace("100x100bb", "600x600bb")


async def _search(
    http: httpx.AsyncClient,
    term: str,
    entity: str,
) -> list[dict[str, Any]]:
    response = await http.get(
        ITUNES_SEARCH_URL,
        params={"term": term, "entity": entity, "limit": 20},
        headers={"Accept": "application/json", "User-Agent": "RadioMetadata/1.0"},
    )
    response.raise_for_status()
    payload = response.json()
    results = payload.get("results", []) if isinstance(payload, dict) else []
    return results if isinstance(results, list) else []


async def _search_deezer(http: httpx.AsyncClient, artist: str, title: str) -> dict[str, Any] | None:
    response = await http.get(
        DEEZER_SEARCH_URL,
        params={"q": f'artist:"{artist}" track:"{title}"', "limit": 25},
        headers={"Accept": "application/json", "User-Agent": "RadioMetadata/1.0"},
    )
    response.raise_for_status()
    payload = response.json()
    results = payload.get("data", []) if isinstance(payload, dict) else []
    wanted_artist, wanted_title = _normalize(artist), _normalize(title)
    for item in results if isinstance(results, list) else []:
        if (
            _normalize(item.get("artist", {}).get("name")) == wanted_artist
            and _normalize(item.get("title")) == wanted_title
        ):
            album_data = item.get("album") if isinstance(item.get("album"), dict) else {}
            candidate = str(album_data.get("cover_xl") or album_data.get("cover_big") or "").strip()
            parsed = urlsplit(candidate)
            if parsed.scheme == "https" and parsed.hostname and parsed.hostname.endswith(".dzcdn.net") and not parsed.username and not parsed.password:
                return {"artwork_url": candidate, "source": "Deezer Search"}
    return None


async def lookup_artwork(metadata: dict[str, Any], client: httpx.AsyncClient | None = None, *, fallback_url: str = "", provider_order: list[str] | None = None) -> dict[str, Any]:
    """Fill missing artwork using exact normalized song matching, then exact album fallback."""
    if str(metadata.get("art") or "").strip():
        return metadata
    fallback = str(fallback_url or "").strip()
    parsed_fallback = urlsplit(fallback)
    if parsed_fallback.scheme != "https" or not parsed_fallback.hostname or parsed_fallback.username or parsed_fallback.password:
        fallback = ""
    def with_fallback(value: dict[str, Any]) -> dict[str, Any]:
        if fallback and not str(value.get("art") or "").strip():
            return {**value, "art": fallback, "artwork_source": "Configured fallback"}
        return value
    artist = str(metadata.get("artist") or "").strip()
    title = str(metadata.get("title") or "").strip()
    album = str(metadata.get("album") or "").strip()
    if not artist or not title or title.casefold() in {"unknown", "unknown title"}:
        return with_fallback(metadata)

    cache_key = _key(artist, title, album)
    cached = get_artwork_cache(cache_key)
    now = datetime.now(timezone.utc)
    if cached and cached.get("expires_at"):
        try:
            expiry = datetime.fromisoformat(cached["expires_at"])
            if expiry > now:
                if cached.get("artwork_url"):
                    return {**metadata, "art": cached["artwork_url"], "artwork_source": cached.get("source") or "iTunes Search"}
                return with_fallback(metadata)
        except (TypeError, ValueError):
            pass

    owns_client = client is None
    http = client or httpx.AsyncClient(
        timeout=httpx.Timeout(LOOKUP_TIMEOUT_SECONDS, connect=3.0),
        follow_redirects=False,
    )
    try:
        artwork_url = ""
        source = ""
        order = provider_order if isinstance(provider_order, list) and len(provider_order) == 2 and set(provider_order) == {"itunes", "deezer"} else ["itunes", "deezer"]
        for provider in order:
            if provider == "itunes":
                try:
                    song_results = await _search(http, f"{artist} {title}", "song")
                    match = _best_match(song_results, artist, title)
                    match_source = "iTunes Search"
                    if not match and album:
                        album_results = await _search(http, f"{artist} {album}", "album")
                        match = _best_album_match(album_results, artist, album)
                        if match:
                            match_source = "iTunes Album Search"
                    if match:
                        candidate = str(match.get("artworkUrl100") or match.get("artworkUrl60") or match.get("artworkUrl") or "").strip()
                        parsed = urlsplit(candidate)
                        if parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password:
                            artwork_url = _large_artwork_url(candidate)
                            source = match_source
                except (httpx.HTTPError, ValueError, TypeError, KeyError):
                    pass
            elif provider == "deezer":
                try:
                    deezer_match = await _search_deezer(http, artist, title)
                    if deezer_match:
                        artwork_url = deezer_match["artwork_url"]
                        source = deezer_match["source"]
                except (httpx.HTTPError, ValueError, TypeError, KeyError):
                    pass
            if artwork_url:
                break

        ttl = timedelta(days=POSITIVE_CACHE_DAYS) if artwork_url else timedelta(hours=NEGATIVE_CACHE_HOURS)
        save_artwork_cache({
            "cache_key": cache_key,
            "artist": artist,
            "title": title,
            "artwork_url": artwork_url,
            "expires_at": (now + ttl).isoformat(),
            "source": source,
        })
        if artwork_url:
            return {**metadata, "art": artwork_url, "artwork_source": source}
        return with_fallback(metadata)
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        return with_fallback(metadata)
    finally:
        if owns_client:
            await http.aclose()
