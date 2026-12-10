import unittest
from datetime import datetime, timezone

from app.metadata.scheduling import schedule_is_active


class InputScheduleDateExceptionTests(unittest.TestCase):
    def schedule(self, **overrides):
        item = {
            "id": "schedule-a",
            "station_id": "station-a",
            "input_id": "primary",
            "days": [0, 1, 2, 3, 4],
            "start_time": "09:00",
            "end_time": "17:00",
            "timezone": "America/Chicago",
            "priority": 10,
            "enabled": True,
            "included_dates": [],
            "excluded_dates": [],
        }
        item.update(overrides)
        return item

    def test_excluded_date_suppresses_regular_weekday(self):
        # Monday 10:00 Central, excluded as a holiday.
        now = datetime(2026, 1, 5, 16, 0, tzinfo=timezone.utc)
        item = self.schedule(excluded_dates=["2026-01-05"])
        self.assertFalse(schedule_is_active(item, now))

    def test_included_date_activates_weekend(self):
        # Saturday 10:00 Central, not normally selected by weekday rules.
        now = datetime(2026, 1, 10, 16, 0, tzinfo=timezone.utc)
        item = self.schedule(included_dates=["2026-01-10"])
        self.assertTrue(schedule_is_active(item, now))

    def test_exclusion_takes_precedence_over_inclusion(self):
        now = datetime(2026, 1, 10, 16, 0, tzinfo=timezone.utc)
        item = self.schedule(
            included_dates=["2026-01-10"],
            excluded_dates=["2026-01-10"],
        )
        self.assertFalse(schedule_is_active(item, now))

    def test_overnight_exception_uses_start_date(self):
        item = self.schedule(
            days=[0],
            start_time="22:00",
            end_time="02:00",
            excluded_dates=["2026-01-05"],
        )
        # Tuesday 01:00 Central belongs to Monday's overnight window.
        now = datetime(2026, 1, 6, 7, 0, tzinfo=timezone.utc)
        self.assertFalse(schedule_is_active(item, now))

    def test_included_date_still_obeys_time_window(self):
        item = self.schedule(included_dates=["2026-01-10"])
        before_window = datetime(2026, 1, 10, 14, 0, tzinfo=timezone.utc)
        self.assertFalse(schedule_is_active(item, before_window))


if __name__ == "__main__":
    unittest.main()
