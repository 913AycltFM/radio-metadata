import unittest
from unittest.mock import patch

from app.database import (
    initialize_database, save_merge_profile, get_merge_profile, list_merge_profiles,
)


class MergeProfileDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = __import__("tempfile").TemporaryDirectory()
        self.env = patch.dict("os.environ", {"RADIO_METADATA_DB": self.temp.name + "/test.sqlite3"})
        self.env.start()
        initialize_database()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def test_profile_round_trip_and_update(self):
        saved = save_merge_profile({
            "station_id": "station_a",
            "source_ids": ["source_a", "source_b", "artwork"],
            "priorities": {"artist": ["source_a", "source_b"]},
            "fallback": {"title": "Station ID"},
        })
        self.assertEqual(saved["source_ids"], ["source_a", "source_b", "artwork"])
        self.assertEqual(saved["priorities"]["artist"], ["source_a", "source_b"])
        self.assertEqual(get_merge_profile("station_a")["fallback"]["title"], "Station ID")
        save_merge_profile({"station_id": "station_a", "priorities": {"title": ["source_b"]}, "fallback": {}})
        self.assertEqual(get_merge_profile("station_a")["priorities"], {"title": ["source_b"]})
        self.assertEqual(get_merge_profile("station_a")["source_ids"], [])

    def test_list_profiles(self):
        save_merge_profile({"station_id": "one", "priorities": {}, "fallback": {}})
        save_merge_profile({"station_id": "two", "priorities": {}, "fallback": {}})
        self.assertEqual([p["station_id"] for p in list_merge_profiles()], ["one", "two"])


if __name__ == "__main__":
    unittest.main()
