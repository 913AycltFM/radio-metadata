# Input Scheduling

Radio Metadata can select which enabled metadata input supplies a station according to a weekly schedule and date-specific exceptions.

## Weekly schedule

Each schedule selects one input for one station and includes:

- Days of the week (Monday through Sunday).
- Start and end times in 24-hour format.
- An IANA time zone such as `America/Chicago`.
- A priority, where the lowest number is preferred.
- An enabled/disabled switch.

Overnight windows belong to the day on which they start. For example, a Monday 22:00–02:00 schedule remains active into early Tuesday.

## Date exceptions

Each schedule can also contain two optional date lists. Enter dates as comma-separated `YYYY-MM-DD` values.

- **Extra active dates** include a calendar date even when its weekday is not selected. The normal start/end time window still applies.
- **Skip dates / holidays** disable that schedule for the selected local calendar date, even when the weekly schedule would normally be active.
- Skip dates take precedence if the same date appears in both lists.
- For an overnight window, exceptions are evaluated against the local date on which the window started. Thus, excluding Monday also excludes the after-midnight portion of a Monday-night schedule on Tuesday morning.

These are explicit calendar-date exceptions, not an automatically maintained public-holiday calendar. Add the dates relevant to the station's market and year.

## Source selection and failover

When multiple schedules are active for a station, Radio Metadata sorts them by ascending priority and selects the first enabled, online input. Offline or disabled inputs are skipped. The schedule preview endpoint reports the active candidates and selected source.

## API

- `GET /api/input-schedules` — list schedules and their date exceptions.
- `POST /api/input-schedules` — create a schedule.
- `PUT /api/input-schedules/{schedule_id}` — update a schedule.
- `DELETE /api/input-schedules/{schedule_id}` — delete a schedule.
- `GET /api/input-schedules/resolve/{station_id}` — preview the current selection.

Example schedule payload:

```json
{
  "station_id": "main_fm",
  "input_id": "primary",
  "days": [0, 1, 2, 3, 4],
  "included_dates": ["2026-12-26"],
  "excluded_dates": ["2026-12-25"],
  "start_time": "06:00",
  "end_time": "18:00",
  "timezone": "America/Chicago",
  "priority": 10,
  "enabled": true
}
```

Date lists are optional and default to empty, preserving existing weekly schedules during database upgrades.
