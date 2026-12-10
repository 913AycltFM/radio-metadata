from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.database import get_artwork_cache, save_artwork_cache


ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
LOOKUP_TIMEOUT_SECONDS = 6.0
POSITIVE_CACHE_DAYS = 180
NEGATIVE_CACHE_HOURS = 24


def _key(artist: str, title: str) -> str:
    return f"{artist.strip().casefold()}|{title.strip().casefold()}"


def _normalize(value: Any) -> str:
    return " ".join(str(value or "").casefold().split())


def _best_match(results: list[dict[str, Any]], artist: str, title: str) -> dict[str, Any] | None:
    wanted_artist, wanted_title = _normalize(artist), _normalize(title)
    candidates = []
    for item in results:
        result_artist = _normalize(item.get("artistName"))
        result_title = _normalize(item.get("trackName"))
        if not result_artist or not result_title:
            continue
        score = (result_artist == wanted_artist, result_title == wanted_title)
        if score == (True, True):
            candidates.append((score, item))
    if not candidates:
        return None
    candidates.sort(key=lambda candidate: candidate[0], reverse=True)
    return candidates[0][1]


def _large_artwork_url(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme != "https" or parsed.hostname not in {"is1-ssl.mzstatic.com", "is2-ssl.mzstatic.com", "is3-ssl.mzstatic.com", "is4-ssl.mzstatic.com", "is5-ssl.mzstatic.com"}:
        return value
    return value.replace("100x100bb", "600x600bb")


async def lookup_artwork(metadata: dict[str, Any], client: httpx.AsyncClient | None = None) -> dict[str, Any]:
    """Fill missing artwork from the public iTunes Search API, using a persistent positive/negative cache."""
    if str(metadata.get("art") or "").strip():
        return metadata
    artist = str(metadata.get("artist") or "").strip()
    title = str(metadata.get("title") or "").strip()
    if not artist or not title or title.casefold() in {"unknown", "unknown title"}:
        return metadata

    cache_key = _key(artist, title)
    cached = get_artwork_cache(cache_key)
    now = datetime.now(timezone.utc)
    if cached and cached.get("expires_at"):
        try:
            expiry = datetime.fromisoformat(cached["expires_at"])
            if expiry > now:
                if cached.get("artwork_url"):
                    return {**metadata, "art": cached["artwork_url"], "artwork_source": "iTunes Search"}
                return metadata
        except (TypeError, ValueError):
            pass

    owns_client = client is None
    http = client or httpx.AsyncClient(timeout=httpx.Timeout(LOOKUP_TIMEOUT_SECONDS, connect=3.0), follow_redirects=False)
    try:
        response = await http.get(
            ITUNES_SEARCH_URL,
            params={"term": f"{artist} {title}", "entity": "song", "limit": 10},
            headers={"Accept": "application/json", "User-Agent": "RadioMetadata/1.0"},
        )
        response.raise_for_status()
        payload = response.json()
        results = payload.get("results", []) if isinstance(payload, dict) else []
        match = _best_match(results if isinstance(results, list) else [], artist, title)
        artwork_url = ""
        if match:
            candidate = str(match.get("artworkUrl100") or match.get("artworkUrl60") or "").strip()
            parsed = urlsplit(candidate)
            if parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password:
                artwork_url = _large_artwork_url(candidate)
        ttl = timedelta(days=POSITIVE_CACHE_DAYS) if artwork_url else timedelta(hours=NEGATIVE_CACHE_HOURS)
        save_artwork_cache({
            "cache_key": cache_key,
            "artist": artist,
            "title": title,
            "artwork_url": artwork_url,
            "expires_at": (now + ttl).isoformat(),
        })
        if artwork_url:
            return {**metadata, "art": artwork_url, "artwork_source": "iTunes Search"}
        return metadata
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        return metadata
    finally:
        if owns_client:
            await http.aclose()
