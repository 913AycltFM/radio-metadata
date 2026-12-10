from __future__ import annotations

from typing import Any


def apply_artwork(metadata: dict[str, Any], entries: list[dict[str, Any]]) -> dict[str, Any]:
    """Fill or replace a metadata artwork URL using the highest-priority matching library entry."""
    artist = str(metadata.get("artist") or "").strip().casefold()
    album = str(metadata.get("album") or "").strip().casefold()
    station_id = str(metadata.get("station_id") or metadata.get("id") or "").strip()
    candidates = []
    for item in entries:
        if not item.get("enabled", True):
            continue
        scope = str(item.get("station_id") or "*")
        if scope not in {"*", station_id}:
            continue
        artist_match = str(item.get("artist_match") or "").strip().casefold()
        album_match = str(item.get("album_match") or "").strip().casefold()
        mode = item.get("match_type", "exact")
        def matches(value: str, pattern: str) -> bool:
            if not pattern:
                return True
            return value == pattern if mode == "exact" else pattern in value
        if not matches(artist, artist_match) or not matches(album, album_match):
            continue
        if not artist_match and not album_match:
            continue
        specificity = (2 if scope == station_id and scope != "*" else 0) + (2 if mode == "exact" else 0) + bool(artist_match) + bool(album_match)
        candidates.append((specificity, -int(item.get("priority", 100)), item))
    if not candidates:
        return metadata
    candidates.sort(key=lambda value: (value[0], value[1]), reverse=True)
    selected = candidates[0][2]
    if metadata.get("art") and not selected.get("replace_existing"):
        return metadata
    return {**metadata, "art": selected["artwork_url"], "artwork_library_id": selected["id"], "artwork_library_name": selected["name"]}


def preview_artwork(metadata: dict[str, Any], entries: list[dict[str, Any]]) -> dict[str, Any]:
    result = apply_artwork(dict(metadata), entries)
    return {
        "metadata": result,
        "matched": bool(result.get("artwork_library_id")),
        "match_id": result.get("artwork_library_id"),
        "match_name": result.get("artwork_library_name"),
        "preview_only": True,
    }
