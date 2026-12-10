import os
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from app.database import (
    get_active_scheduled_message, get_scheduled_message, initialize_database, save_scheduled_message,
)
from app import main
from pydantic import ValidationError


class RecurringScheduledMessageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"RADIO_METADATA_DB": os.path.join(self.temp.name, "test.sqlite3")})
        self.env.start()
        initialize_database()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def save(self, **overrides):
        item = {
            "id": "weekly-promo", "name": "Weekly promo", "station_id": "main",
            "artist": "Station", "title": "Morning show", "album": "", "artwork_url": "",
            "starts_at": "2026-12-07T14:00:00+00:00",
            "ends_at": "2026-12-31T16:00:00+00:00",
            "recurrence_days": [0, 2, 4], "recurrence_timezone": "America/Chicago",
            "enabled": True,
        }
        item.update(overrides)
        return save_scheduled_message(item)

    def test_edit_lookup_decodes_weekdays(self):
        self.save()
        self.assertEqual(get_scheduled_message("weekly-promo")["recurrence_days"], [0, 2, 4])

    def test_api_model_accepts_weekly_recurrence_and_rejects_invalid_values(self):
        base = {
            "name": "Weekly promo", "title": "Morning show",
            "starts_at": datetime(2026, 12, 7, 14, tzinfo=timezone.utc),
            "ends_at": datetime(2026, 12, 31, 16, tzinfo=timezone.utc),
            "recurrence_days": [0, 2, 4], "recurrence_timezone": "America/Chicago",
        }
        model = main.ScheduledMessage(**base)
        self.assertEqual(model.recurrence_days, [0, 2, 4])
        with self.assertRaises(ValidationError):
            main.ScheduledMessage(**{**base, "recurrence_days": [0, 7]})
        with self.assertRaises(ValidationError):
            main.ScheduledMessage(**{**base, "recurrence_timezone": "Not/A_Timezone"})

    def test_weekly_schedule_uses_station_timezone_and_selected_weekdays(self):
        self.save()
        # Monday 08:30 in Chicago (14:30 UTC).
        active = get_active_scheduled_message("main", "2026-12-14T14:30:00+00:00")
        self.assertEqual(active["id"], "weekly-promo")
        # Tuesday at the same local time is not selected.
        self.assertIsNone(get_active_scheduled_message("main", "2026-12-15T14:30:00+00:00"))

    def test_weekly_schedule_observes_daily_time_window_and_date_bounds(self):
        self.save()
        self.assertIsNone(get_active_scheduled_message("main", "2026-12-14T13:30:00+00:00"))
        self.assertIsNone(get_active_scheduled_message("main", "2027-01-04T14:30:00+00:00"))

    def test_overnight_recurrence_carries_from_selected_day(self):
        self.save(starts_at="2026-12-07T23:00:00-06:00", ends_at="2026-12-31T02:00:00-06:00",
                  recurrence_days=[0])
        # Tuesday 01:00 Chicago belongs to Monday's overnight schedule.
        active = get_active_scheduled_message("main", "2026-12-15T07:00:00+00:00")
        self.assertEqual(active["id"], "weekly-promo")

    def test_empty_recurrence_days_preserves_one_time_behavior(self):
        self.save(recurrence_days=[])
        self.assertIsNone(get_active_scheduled_message("main", "2026-12-07T13:30:00+00:00"))
        self.assertEqual(get_active_scheduled_message("main", "2026-12-14T14:30:00+00:00")["id"], "weekly-promo")
        self.assertIsNone(get_active_scheduled_message("main", "2027-01-04T14:30:00+00:00"))


if __name__ == "__main__":
    unittest.main()
