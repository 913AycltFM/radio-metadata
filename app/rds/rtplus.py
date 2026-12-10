"""RT+ title/artist tagging preview for RDS RadioText.

This module maps metadata into RT+ content tags and character positions. It
does not encode the ODA application groups or transmit RT+ over an encoder.
"""
from __future__ import annotations

from typing import Any

from app.rds.dispatch import to_rds_ascii

RT_PLUS_AID = 0x4BD7
RT_PLUS_MAX_TEXT_LENGTH = 64
RT_CONTENT_ITEM_TITLE = 1
RT_CONTENT_ITEM_ARTIST = 4


class RTPlusError(ValueError):
    """Raised when RT+ preview metadata cannot be represented safely."""


def build_rtplus_preview(metadata: dict[str, Any]) -> dict[str, Any]:
    """Build an ASCII RadioText string and non-overlapping title/artist tags.

    RT+ positions are character offsets in the exact RadioText string.
    The length marker is the number of additional characters after the
    start character, so a one-character tag has a length marker of zero.
    """
    artist = to_rds_ascii(metadata.get("artist") or "", max_length=300)
    title = to_rds_ascii(metadata.get("title") or "", max_length=500)
    if not title:
        raise RTPlusError("A track title is required to build an RT+ preview.")

    separator = " - " if artist else ""
    radio_text = f"{artist}{separator}{title}"
    truncated = len(radio_text) > RT_PLUS_MAX_TEXT_LENGTH
    radio_text = radio_text[:RT_PLUS_MAX_TEXT_LENGTH]

    candidates: list[dict[str, Any]] = []
    if artist and radio_text.startswith(artist):
        candidates.append({
            "content_type": RT_CONTENT_ITEM_ARTIST,
            "content_type_name": "ITEM.ARTIST",
            "value": artist,
            "start": 0,
            "length": len(artist) - 1,
        })
    title_start = len(artist) + len(separator)
    if title_start < len(radio_text) and radio_text[title_start:title_start + len(title)] == title:
        candidates.append({
            "content_type": RT_CONTENT_ITEM_TITLE,
            "content_type_name": "ITEM.TITLE",
            "value": title,
            "start": title_start,
            "length": len(title) - 1,
        })

    # IEC RT+ uses two tag slots. A tag longer than 32 characters must be
    # assigned to slot 1; all other tags can use either available slot.
    long_tags = [tag for tag in candidates if tag["length"] > 31]
    if len(long_tags) > 1:
        raise RTPlusError("Two RT+ tags longer than 32 characters cannot fit in one application group.")
    slots: dict[int, dict[str, Any]] = {}
    for tag in long_tags:
        slots[1] = tag
        tag["tag_slot"] = 1
    for tag in candidates:
        if "tag_slot" in tag:
            continue
        slot = 1 if 1 not in slots else 2
        slots[slot] = tag
        tag["tag_slot"] = slot

    tags = sorted(candidates, key=lambda tag: tag["start"])
    for previous, current in zip(tags, tags[1:]):
        previous_end = previous["start"] + previous["length"]
        if current["start"] <= previous_end:
            raise RTPlusError("RT+ tag ranges must not overlap.")

    return {
        "aid": f"0x{RT_PLUS_AID:04X}",
        "radio_text": radio_text,
        "tags": tags,
        "truncated": truncated,
        "tagged_fields": [tag["content_type_name"] for tag in tags],
        "untagged_fields": [
            name for name, value in (("ITEM.ARTIST", artist), ("ITEM.TITLE", title))
            if value and name not in {tag["content_type_name"] for tag in tags}
        ],
        "transmission": "Preview only — RT+ ODA group encoding and live encoder transmission are not implemented yet.",
    }
