from __future__ import annotations

from typing import Any

from app.metadata.text import to_ascii_text

RULE_FIELDS = ("artist", "title", "album", "art", "next_title", "duration", "asset_type")
RULE_ACTIONS = (
    "trim", "uppercase", "lowercase", "titlecase", "replace", "prefix",
    "suffix", "truncate", "drop_if_contains", "drop_if_equals",
    "drop_if_less_than", "drop_if_not_in", "ascii",
)


def apply_data_rules(metadata: dict[str, Any], rules: list[dict[str, Any]], station_id: str | None = None) -> tuple[dict[str, Any], bool, list[str]]:
    """Apply enabled rules in priority order. Returns transformed metadata, accepted flag and applied rule IDs."""
    result = dict(metadata)
    applied: list[str] = []
    ordered = sorted(
        (rule for rule in rules if rule.get("enabled", True) and rule.get("station_id", "*") in {"*", station_id}),
        key=lambda rule: (int(rule.get("priority", 100)), str(rule.get("id", ""))),
    )
    for rule in ordered:
        field = rule.get("field")
        if field not in RULE_FIELDS:
            continue
        raw = result.get(field)
        current = str(raw or "")
        action = rule.get("action")
        find = str(rule.get("find_text") or "")
        replacement = str(rule.get("replace_text") or "")
        value = str(rule.get("value") or "")
        rule_id = str(rule.get("id", ""))

        if action == "drop_if_less_than":
            try:
                actual = float(raw)
                minimum = float(value)
            except (TypeError, ValueError):
                continue
            if actual < minimum:
                return result, False, applied + [rule_id]
            continue
        if action == "drop_if_not_in":
            allowed = {entry.strip().casefold() for entry in value.split(",") if entry.strip()}
            if allowed and current.casefold() not in allowed:
                return result, False, applied + [rule_id]
            continue

        if action == "trim":
            updated = current.strip()
        elif action == "uppercase":
            updated = current.upper()
        elif action == "lowercase":
            updated = current.lower()
        elif action == "titlecase":
            updated = current.title()
        elif action == "replace":
            updated = current.replace(find, replacement) if find else current
        elif action == "ascii":
            updated = to_ascii_text(current)
        elif action == "prefix":
            updated = value + current
        elif action == "suffix":
            updated = current + value
        elif action == "truncate":
            updated = current[:max(0, int(rule.get("max_length") or 0))] if int(rule.get("max_length") or 0) else current
        elif action == "drop_if_contains" and find and find.casefold() in current.casefold():
            return result, False, applied + [rule_id]
        elif action == "drop_if_equals" and current.casefold() == value.casefold():
            return result, False, applied + [rule_id]
        else:
            continue
        if updated != current:
            result[field] = updated
            applied.append(rule_id)
    return result, True, applied
