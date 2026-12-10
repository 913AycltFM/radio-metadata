import os
import tempfile
import unittest
from unittest.mock import patch

from app.database import (
    delete_input_schedule, get_input_schedule, initialize_database,
    list_input_schedules, save_input_schedule,
)


class InputScheduleDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"RADIO_METADATA_DB": os.path.join(self.temp.name, "test.sqlite3")})
        self.env.start()
        initialize_database()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def test_schedule_round_trip_and_update(self):
        item = {
            "id": "weekday-main", "station_id": "main-fm", "input_id": "primary",
            "days": [0, 1, 2, 3, 4], "start_time": "08:00", "end_time": "17:00",
            "timezone": "America/Chicago", "priority": 10, "enabled": True,
        }
        saved = save_input_schedule(item)
        self.assertEqual(saved["days"], [0, 1, 2, 3, 4])
        self.assertEqual(get_input_schedule("weekday-main")["timezone"], "America/Chicago")
        self.assertEqual(len(list_input_schedules("main-fm")), 1)

        item["priority"] = 20
        item["enabled"] = False
        updated = save_input_schedule(item)
        self.assertEqual(updated["priority"], 20)
        self.assertFalse(updated["enabled"])

    def test_delete_schedule(self):
        save_input_schedule({
            "id": "remove-me", "station_id": "station", "input_id": "input",
            "days": [6], "start_time": "10:00", "end_time": "11:00",
            "timezone": "UTC", "priority": 1, "enabled": True,
        })
        self.assertTrue(delete_input_schedule("remove-me"))
        self.assertIsNone(get_input_schedule("remove-me"))
        self.assertFalse(delete_input_schedule("remove-me"))


if __name__ == "__main__":
    unittest.main()
