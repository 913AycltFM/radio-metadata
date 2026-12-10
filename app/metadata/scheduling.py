"""Timezone-aware weekly input schedule selection."""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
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
    """Check a weekly window. Overnight windows belong to their start day."""
    if now.tzinfo is None:
        raise ScheduleError("Current time must be timezone-aware")
    try:
        zone = ZoneInfo(str(schedule["timezone"]))
    except (KeyError, ZoneInfoNotFoundError) as exc:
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

    weekday = local_now.weekday()
    if start < end:
        return weekday in days and start <= local_time < end

    # For an overnight window, the after-midnight portion belongs to yesterday.
    if local_time >= start:
        return weekday in days
    if local_time < end:
        return (weekday - 1) % 7 in days
    return False


def resolve_input_schedule(
    schedules: list[dict[str, Any]],
    inputs_by_id: dict[str, dict[str, Any]],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Choose the first online input by priority; retain offline candidates for failover diagnostics."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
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
