from __future__ import annotations

import csv
import io
import re
from typing import Any


def _duration_seconds(value: Any) -> int | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        if re.fullmatch(r"\d{1,2}:\d{2}(?::\d{2})?", raw):
            parts = [int(part) for part in raw.split(":")]
            if len(parts) == 2:
                if parts[1] >= 60:
                    return None
                total = parts[0] * 60 + parts[1]
            else:
                if parts[1] >= 60 or parts[2] >= 60:
                    return None
                total = parts[0] * 3600 + parts[1] * 60 + parts[2]
        else:
            numeric = float(raw)
            if not numeric.is_integer():
                return None
            total = int(numeric)
        return total if 0 <= total <= 86400 else None
    except (TypeError, ValueError):
        return None


def parse_westwoodone_datagram(
    payload: bytes | str,
    *,
    format_mode: str = "auto",
    delimiter: str = ",",
    mapping: dict[str, int] | None = None,
    dps_pattern: str = r"DPS=\s*(?:Now Playing\s+)?(?P<title>.*?)\s+by\s+(?P<artist>.+)",
) -> dict[str, Any]:
    """Parse configurable WestwoodOne UDP text; packet layout is station-configured."""
    text = payload.decode("utf-8-sig", errors="strict") if isinstance(payload, bytes) else str(payload)
    text = text.strip().strip("\x00")
    if not text or len(text.encode("utf-8")) > 8192:
        raise ValueError("WestwoodOne UDP datagram is empty or exceeds 8 KiB.")
    mode = "dps" if format_mode == "auto" and text[:4].upper() == "DPS=" else ("delimited" if format_mode == "auto" else format_mode)
    if mode == "dps":
        try:
            match = re.search(dps_pattern, text, flags=re.IGNORECASE | re.DOTALL)
        except re.error as exc:
            raise ValueError("WestwoodOne DPS pattern is invalid. Correct the configured regular expression.") from exc
        if not match:
            raise ValueError("WestwoodOne DPS datagram did not match the configured named-group pattern. Check the DPS template and regex.")
        values = match.groupdict()
        title = str(values.get("title") or "").strip()
        artist = str(values.get("artist") or "").strip()
        duration = _duration_seconds(values.get("duration"))
    elif mode == "delimited":
        if delimiter not in {",", ";", "\t", "|"}:
            raise ValueError("WestwoodOne delimiter must be comma, semicolon, tab, or pipe.")
        try:
            row = next(csv.reader(io.StringIO(text), delimiter=delimiter, strict=True))
        except (csv.Error, StopIteration) as exc:
            raise ValueError("WestwoodOne delimited datagram is not valid CSV text.") from exc
        columns = mapping if mapping is not None else {"title": 0, "artist": 1, "duration": 2}
        if not isinstance(columns, dict):
            raise ValueError("WestwoodOne column mapping must be a JSON object.")
        if set(columns) - {"title", "artist", "duration"}:
            raise ValueError("WestwoodOne column mapping contains an unsupported field.")
        for required_field in ("title", "artist"):
            index = columns.get(required_field)
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= 65535:
                raise ValueError(f"WestwoodOne {required_field} column must be a zero-based non-negative integer.")
        if "duration" in columns:
            index = columns["duration"]
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= 65535:
                raise ValueError("WestwoodOne duration column must be a zero-based non-negative integer.")
        def field(name: str) -> str:
            index = columns.get(name)
            return str(row[index]).strip() if isinstance(index, int) and not isinstance(index, bool) and index < len(row) else ""
        title, artist, duration = field("title"), field("artist"), _duration_seconds(field("duration"))
    else:
        raise ValueError("Choose Auto, DPS= text, or delimited text for WestwoodOne format.")
    if not title or not artist:
        raise ValueError("WestwoodOne datagram must provide both a non-empty title and artist. Review the configured format, regex, or column mapping.")
    return {"title": title[:500], "artist": artist[:300], "duration": duration}
