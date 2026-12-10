# Scheduled messages

Scheduled messages can run once or repeat on selected weekdays.

- **One-time:** Leave every weekday unchecked. The message is active only between its start and end timestamps.
- **Weekly:** Select one or more weekdays and choose an IANA time zone (for example, `America/Chicago`). The local clock times from the start and end fields are reused on each selected weekday, bounded by the start and end calendar dates.
- **Overnight:** If the end clock time is earlier than the start clock time, the schedule continues after midnight. The weekday selection applies to the day the schedule starts.
- **Priority:** A live override takes priority over a scheduled message. A station-specific scheduled message takes priority over an all-stations message.

Existing schedules are migrated automatically. Their recurrence days default to an empty list, preserving their one-time behavior.

The API accepts optional `recurrence_days` (unique integers 0–6, Monday–Sunday) and `recurrence_timezone` (IANA time-zone name).