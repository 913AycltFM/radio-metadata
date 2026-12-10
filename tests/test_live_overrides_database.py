import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import database


class LiveOverrideDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "radio-metadata.sqlite3"
        self.path_patch = patch.object(database, "database_path", return_value=self.db_path)
        self.path_patch.start()
        database.initialize_database()

    def tearDown(self):
        self.path_patch.stop()
        self.tempdir.cleanup()

    def item(self, override_id="override-a", station_id="station-a", title="Manual message"):
        return {
            "id": override_id,
            "name": "Station announcement",
            "station_id": station_id,
            "artist": "Example FM",
            "title": title,
            "album": "",
            "artwork_url": "",
            "expires_at": None,
            "enabled": True,
        }

    def test_live_override_round_trip_and_clear(self):
        saved = database.save_live_override(self.item())
        self.assertEqual(saved["title"], "Manual message")
        self.assertTrue(saved["enabled"])
        self.assertEqual(database.get_live_override("override-a")["station_id"], "station-a")
        self.assertTrue(database.delete_live_override("override-a"))
        self.assertFalse(database.delete_live_override("override-a"))

    def test_only_one_override_per_station_and_latest_replaces(self):
        database.save_live_override(self.item())
        saved = database.save_live_override(self.item("override-b", title="Updated message"))
        self.assertEqual(saved["id"], "override-b")
        self.assertEqual(len(database.list_live_overrides()), 1)
        self.assertEqual(database.list_live_overrides()[0]["title"], "Updated message")

    def test_station_specific_override_precedes_global_override(self):
        database.save_live_override(self.item("global", "*", "Global"))
        database.save_live_override(self.item("specific", "station-a", "Specific"))
        active = database.get_active_live_override("station-a", "2026-12-10T12:00:00+00:00")
        self.assertEqual(active["id"], "specific")

    def test_expired_override_is_not_active(self):
        expired = self.item()
        expired["expires_at"] = "2020-01-01T00:00:00+00:00"
        database.save_live_override(expired)
        self.assertIsNone(database.get_active_live_override("station-a", "2026-12-10T12:00:00+00:00"))


if __name__ == "__main__":
    unittest.main()
