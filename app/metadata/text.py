from __future__ import annotations

import unicodedata
from typing import Any

# Characters that do not decompose use readable ASCII equivalents.
CHARACTER_SUBSTITUTIONS = {
    "ß": "ss", "ẞ": "SS", "Æ": "AE", "æ": "ae", "Œ": "OE", "œ": "oe",
    "Ø": "O", "ø": "o", "Ð": "D", "ð": "d", "Þ": "TH", "þ": "th",
    "Ł": "L", "ł": "l", "Đ": "D", "đ": "d", "ı": "i",
    "“": '"', "”": '"', "„": '"', "‟": '"', "‘": "'", "’": "'",
    "‚": "'", "‛": "'", "–": "-", "—": "-", "―": "-", "‐": "-",
    "‑": "-", "‒": "-", "…": "...", "•": "*", "·": "*",
    "©": "(c)", "®": "(R)", "™": "(TM)", "°": " degrees ",
    "×": "x", "÷": "/", " ": " ",
}


def to_ascii_text(value: Any, *, preserve_newlines: bool = True) -> str:
    """Transliterate Unicode text into printable ASCII for legacy radio systems."""
    text = str(value or "")
    for source, replacement in CHARACTER_SUBSTITUTIONS.items():
        text = text.replace(source, replacement)
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    if preserve_newlines:
        return "".join(
            char if 0x20 <= ord(char) <= 0x7E or char in "\r\n\t" else " "
            for char in ascii_text
        )
    return "".join(char if 0x20 <= ord(char) <= 0x7E else " " for char in ascii_text)
