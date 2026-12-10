import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import database


class ScheduledMessageDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "radio-metadata.sqlite3"
        self.path_patch = patch.object(database, "database_path", return_value=self.db_path)
        self.path_patch.start()
        database.initialize_database()

    def tearDown(self):
        self.path_patch.stop()
        self.tempdir.cleanup()

    def message(self, message_id="promo-1", station_id="station-a", starts_at="2026-12-10T10:00:00+00:00", ends_at="2026-12-10T11:00:00+00:00"):
        return {
            "id": message_id, "name": "Morning Promo", "station_id": station_id,
            "artist": "Station", "title": "Tune in now", "album": "",
            "artwork_url": "", "starts_at": starts_at, "ends_at": ends_at,
            "enabled": True,
        }

    def test_scheduled_message_round_trip_and_delete(self):
        saved = database.save_scheduled_message(self.message())
        self.assertEqual(saved["id"], "promo-1")
        self.assertTrue(saved["enabled"])
        self.assertEqual(len(database.list_scheduled_messages()), 1)
        self.assertTrue(database.delete_scheduled_message("promo-1"))
        self.assertFalse(database.delete_scheduled_message("promo-1"))

    def test_active_station_specific_message_wins_over_global(self):
        database.save_scheduled_message(self.message("global", "*"))
        database.save_scheduled_message(self.message("local", "station-a"))
        active = database.get_active_scheduled_message("station-a", "2026-12-10T10:30:00+00:00")
        self.assertEqual(active["id"], "local")

    def test_message_is_inactive_outside_time_window_or_when_disabled(self):
        database.save_scheduled_message(self.message())
        self.assertIsNone(database.get_active_scheduled_message("station-a", "2026-12-10T09:59:59+00:00"))
        self.assertIsNone(database.get_active_scheduled_message("station-a", "2026-12-10T11:00:00+00:00"))
        database.save_scheduled_message(self.message("disabled", "station-a", ends_at="2026-12-10T12:00:00+00:00") | {"enabled": False})
        self.assertIsNone(database.get_active_scheduled_message("station-a", "2026-12-10T11:30:00+00:00"))


if __name__ == "__main__":
    unittest.main()
