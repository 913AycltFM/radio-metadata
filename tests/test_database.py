import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import database


class SongHistoryTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "history.sqlite3"
        self.path_patch = patch.object(database, "database_path", return_value=self.db_path)
        self.path_patch.start()
        database.initialize_database()

    def tearDown(self):
        self.path_patch.stop()
        self.tempdir.cleanup()

    def station(self, title="Test Track", artist="Test Artist"):
        return {
            "id": "main", "name": "Test Station", "shortcode": "test_station",
            "title": title, "artist": artist, "album": "Test Album",
            "art": "https://example.invalid/art.jpg",
        }

    def test_records_first_observation(self):
        self.assertTrue(database.record_now_playing(self.station(), "2026-12-10T12:00:00+00:00"))
        self.assertEqual(len(database.get_song_history()), 1)

    def test_does_not_duplicate_same_track(self):
        stamp = "2026-12-10T12:00:00+00:00"
        self.assertTrue(database.record_now_playing(self.station(), stamp))
        self.assertFalse(database.record_now_playing(self.station(), stamp))
        self.assertEqual(len(database.get_song_history()), 1)

    def test_records_track_change(self):
        self.assertTrue(database.record_now_playing(self.station(), "2026-12-10T12:00:00+00:00"))
        self.assertTrue(database.record_now_playing(self.station("Another Track"), "2026-12-10T12:04:00+00:00"))
        self.assertEqual(len(database.get_song_history()), 2)

    def test_ignores_unknown_title(self):
        self.assertFalse(database.record_now_playing(self.station(title="Unknown title"), "2026-12-10T12:00:00+00:00"))
        self.assertEqual(len(database.get_song_history()), 0)

    def test_station_filter_and_limit(self):
        database.record_now_playing(self.station(), "2026-12-10T12:00:00+00:00")
        hd2 = self.station()
        hd2.update(id="hd2", name="Test HD2", shortcode="test_hd2")
        database.record_now_playing(hd2, "2026-12-10T12:01:00+00:00")
        self.assertEqual(len(database.get_song_history(limit=1)), 1)
        self.assertEqual(len(database.get_song_history(station_id="hd2")), 1)


if __name__ == "__main__":
    unittest.main()
