"""Timezone-aware weekly input schedule selection with date overrides."""
from __future__ import annotations

from datetime import datetime, time, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class ScheduleError(ValueError):
    pass


def _parse_clock(value: str) -> time:
    try:
        return time.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ScheduleError(f"Invalid schedule time: {value!r}") from exc


def schedule_is_active(schedule: dict[str, Any], now: datetime) -> bool:
    """Check a weekly window with date-specific inclusion and exclusion.

    Date overrides refer to the local date on which an overnight window starts.
    Excluded dates take precedence over included dates.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ScheduleError("Current time must be timezone-aware")
    try:
        zone = ZoneInfo(str(schedule["timezone"]))
    except (KeyError, ZoneInfoNotFoundError, ValueError) as exc:
        raise ScheduleError(f"Unknown time zone: {schedule.get('timezone')}") from exc

    local_now = now.astimezone(zone)
    local_time = local_now.timetz().replace(tzinfo=None)
    start = _parse_clock(str(schedule["start_time"]))
    end = _parse_clock(str(schedule["end_time"]))
    if start == end:
        raise ScheduleError("Start and end times must be different")

    days = {int(day) for day in schedule.get("days", [])}
    if any(day < 0 or day > 6 for day in days):
        raise ScheduleError("Schedule days must be 0 (Monday) through 6 (Sunday)")

    if start < end:
        schedule_date = local_now.date()
        within_window = start <= local_time < end
    elif local_time >= start:
        schedule_date = local_now.date()
        within_window = True
    elif local_time < end:
        schedule_date = (local_now.date() - __import__("datetime").timedelta(days=1))
        within_window = True
    else:
        schedule_date = local_now.date()
        within_window = False

    date_key = schedule_date.isoformat()
    excluded = set(schedule.get("excluded_dates") or [])
    included = set(schedule.get("included_dates") or [])
    if date_key in excluded:
        return False
    if not within_window:
        return False
    if date_key in included:
        return True
    return schedule_date.weekday() in days


def resolve_input_schedule(
    schedules: list[dict[str, Any]],
    inputs_by_id: dict[str, dict[str, Any]],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Choose the first online input by priority; retain offline candidates for failover diagnostics."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ScheduleError("Current time must be timezone-aware")
    active = [
        item for item in schedules
        if item.get("enabled", True) and schedule_is_active(item, now)
    ]
    active.sort(key=lambda item: (int(item.get("priority", 100)), str(item.get("id", ""))))
    candidates = []
    for item in active:
        source = inputs_by_id.get(str(item["input_id"]))
        online = bool(source and source.get("enabled", True) and source.get("online"))
        candidates.append({
            "schedule_id": item["id"],
            "input_id": item["input_id"],
            "priority": int(item.get("priority", 100)),
            "online": online,
        })
        if online:
            return {
                "station_id": item["station_id"],
                "selected_schedule_id": item["id"],
                "selected_input_id": item["input_id"],
                "online": True,
                "candidates": candidates,
            }
    return {
        "station_id": active[0]["station_id"] if active else None,
        "selected_schedule_id": None,
        "selected_input_id": None,
        "online": False,
        "candidates": candidates,
    }
