"""Station-independent metadata merge engine.

The engine combines normalized metadata snapshots from multiple configured inputs.
Per-field source priority is explicit; empty values never overwrite usable values.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

MERGE_FIELDS = ("artist", "title", "album", "art", "duration", "next_title")


def merge_metadata(
    sources: Sequence[Mapping[str, Any]],
    priorities: Mapping[str, Sequence[str]] | None = None,
    fallback: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Merge source snapshots using an ordered list of source IDs per field.

    If a field has no configured priority, source order is used. A source is
    eligible only when its ID is present in the priority list (when configured)
    and its value is meaningful. The result includes per-field provenance.
    """
    priorities = priorities or {}
    fallback = fallback or {}
    by_id = {str(source.get("id") or ""): source for source in sources}
    result: dict[str, Any] = {}
    provenance: dict[str, str] = {}

    for field in MERGE_FIELDS:
        order = priorities.get(field)
        candidate_ids = list(order) if order is not None else list(by_id)
        selected = None
        selected_id = None
        for source_id in candidate_ids:
            source = by_id.get(str(source_id))
            if source is None:
                continue
            value = source.get(field)
            if value is None or (isinstance(value, str) and not value.strip()):
                continue
            if isinstance(value, str) and value.strip().lower() in {
                "unknown", "unknown artist", "unknown title", "n/a", "none"
            }:
                continue
            selected, selected_id = value, str(source_id)
            break
        if selected_id is not None:
            result[field] = selected
            provenance[field] = selected_id
        elif field in fallback:
            result[field] = fallback[field]
            provenance[field] = "fallback"

    # Preserve station identity and operational metadata from the first source
    # without allowing them to override the field-level merge above.
    if sources:
        for field in ("id", "name", "shortcode", "input_type", "online", "is_live", "dj", "listeners", "received_at", "program_name", "program_format", "program_id", "description", "program_start", "program_end", "asset_type", "temperature", "weather_condition", "humidity", "wind_speed", "weather_location"):
            if field in sources[0]:
                result[field] = sources[0][field]
    result["field_sources"] = provenance
    return result
