import unittest
from datetime import datetime, timezone

from app.metadata.scheduling import ScheduleError, resolve_input_schedule, schedule_is_active


class InputScheduleTests(unittest.TestCase):
    def schedule(self, **overrides):
        item = {
            "id": "weekday", "station_id": "station-a", "input_id": "primary",
            "days": [0, 1, 2, 3, 4], "start_time": "09:00",
            "end_time": "17:00", "timezone": "America/Chicago",
            "priority": 10, "enabled": True,
        }
        item.update(overrides)
        return item

    def test_weekday_local_window(self):
        # Monday 10:00 in Chicago during standard time.
        now = datetime(2026, 1, 5, 16, 0, tzinfo=timezone.utc)
        self.assertTrue(schedule_is_active(self.schedule(), now))

    def test_outside_window_and_weekend(self):
        monday_early = datetime(2026, 1, 5, 14, 0, tzinfo=timezone.utc)
        sunday = datetime(2026, 1, 4, 16, 0, tzinfo=timezone.utc)
        self.assertFalse(schedule_is_active(self.schedule(), monday_early))
        self.assertFalse(schedule_is_active(self.schedule(), sunday))

    def test_overnight_window_uses_start_day(self):
        overnight = self.schedule(days=[0], start_time="22:00", end_time="02:00")
        monday_late = datetime(2026, 1, 6, 4, 0, tzinfo=timezone.utc)
        tuesday_early = datetime(2026, 1, 6, 7, 0, tzinfo=timezone.utc)
        self.assertTrue(schedule_is_active(overnight, monday_late))
        self.assertTrue(schedule_is_active(overnight, tuesday_early))
        self.assertFalse(schedule_is_active(overnight, datetime(2026, 1, 7, 7, 0, tzinfo=timezone.utc)))

    def test_priority_falls_back_to_next_online_source(self):
        now = datetime(2026, 1, 5, 16, 0, tzinfo=timezone.utc)
        schedules = [
            self.schedule(id="first", input_id="primary", priority=1),
            self.schedule(id="backup", input_id="backup", priority=2),
        ]
        result = resolve_input_schedule(schedules, {
            "primary": {"enabled": True, "online": False},
            "backup": {"enabled": True, "online": True},
        }, now)
        self.assertEqual(result["selected_input_id"], "backup")
        self.assertEqual([x["online"] for x in result["candidates"]], [False, True])

    def test_disabled_input_is_not_selected(self):
        now = datetime(2026, 1, 5, 16, 0, tzinfo=timezone.utc)
        result = resolve_input_schedule([self.schedule()], {
            "primary": {"enabled": False, "online": True},
        }, now)
        self.assertIsNone(result["selected_input_id"])
        self.assertFalse(result["online"])

    def test_equal_start_end_rejected(self):
        with self.assertRaises(ScheduleError):
            schedule_is_active(self.schedule(start_time="09:00", end_time="09:00"),
                               datetime(2026, 1, 5, 16, 0, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()
