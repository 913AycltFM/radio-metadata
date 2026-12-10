"""Initial UECP metadata delivery helpers for FM RDS/RBDS."""
from __future__ import annotations

import unicodedata
from typing import Any

from app.rds.mec import build_message_field, build_ps_element, build_rt_element
from app.rds.uecp import encode_frame


def to_rds_ascii(value: Any, *, max_length: int = 64) -> str:
    """Transliterate metadata to printable ASCII for the initial UECP text path."""
    punctuation = str(value or "").translate(str.maketrans({
        "—": "-", "–": "-", "‑": "-", "“": '"', "”": '"',
        "‘": "'", "’": "'", "…": "...",
    }))
    normalized = unicodedata.normalize("NFKD", punctuation)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    printable = "".join(char if 0x20 <= ord(char) <= 0x7E else " " for char in ascii_text)
    return " ".join(printable.split())[:max_length]


def build_now_playing_frame(
    profile: dict[str, Any],
    metadata: dict[str, Any],
    *,
    site_address: int = 0,
    encoder_address: int = 0,
    sequence: int = 0,
) -> bytes:
    """Build one UECP frame carrying static PS and dynamic Artist - Title RadioText."""
    ps_name = to_rds_ascii(profile.get("ps_name") or "RADIO", max_length=8) or "RADIO"
    artist = to_rds_ascii(metadata.get("artist") or "", max_length=300)
    title = to_rds_ascii(metadata.get("title") or "", max_length=500)
    if not title:
        raise ValueError("Now-playing metadata must include a title before RDS transmission.")
    radio_text = to_rds_ascii(f"{artist} - {title}" if artist else title, max_length=64)
    message = build_message_field(
        build_ps_element(ps_name),
        build_rt_element(radio_text),
    )
    return encode_frame(
        message,
        site_address=site_address,
        encoder_address=encoder_address,
        sequence=sequence,
    )
