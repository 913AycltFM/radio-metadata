import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class InputScheduleApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"RADIO_METADATA_DB": os.path.join(self.temp.name, "api.sqlite3")})
        self.env.start()
        self.inputs_patch = patch("app.main.list_inputs", return_value=[{
            "id": "primary", "name": "Primary", "enabled": False,
        }])
        self.inputs_patch.start()
        self.client_context = TestClient(main.app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        self.inputs_patch.stop()
        self.env.stop()
        self.temp.cleanup()

    def payload(self):
        return {
            "station_id": "main-fm",
            "input_id": "primary",
            "days": [0, 1, 2, 3, 4],
            "start_time": "08:00",
            "end_time": "17:00",
            "timezone": "America/Chicago",
            "priority": 10,
            "enabled": True,
        }

    def test_schedule_crud(self):
        created = self.client.post("/api/input-schedules", json=self.payload())
        self.assertEqual(created.status_code, 201, created.text)
        schedule_id = created.json()["schedule"]["id"]

        listed = self.client.get("/api/input-schedules?station_id=main-fm")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["count"], 1)

        changed = self.payload()
        changed["priority"] = 5
        updated = self.client.put(f"/api/input-schedules/{schedule_id}", json=changed)
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["schedule"]["priority"], 5)

        deleted = self.client.delete(f"/api/input-schedules/{schedule_id}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get("/api/input-schedules").json()["count"], 0)

    def test_rejects_invalid_timezone_and_equal_times(self):
        invalid_zone = self.payload()
        invalid_zone["timezone"] = "Not/A_Real_Zone"
        self.assertEqual(self.client.post("/api/input-schedules", json=invalid_zone).status_code, 422)

        equal_times = self.payload()
        equal_times["end_time"] = equal_times["start_time"]
        self.assertEqual(self.client.post("/api/input-schedules", json=equal_times).status_code, 422)


if __name__ == "__main__":
    unittest.main()
