import unittest

from app.metadata.rules import apply_data_rules


class DataRuleTests(unittest.TestCase):
    def test_ordered_transformations(self):
        metadata = {"artist": "  THE ARTIST  ", "title": "A SONG", "album": ""}
        rules = [
            {"id": "trim", "station_id": "*", "field": "artist", "action": "trim", "priority": 10},
            {"id": "case", "station_id": "*", "field": "artist", "action": "titlecase", "priority": 20},
            {"id": "prefix", "station_id": "main", "field": "title", "action": "prefix", "value": "LIVE: ", "priority": 30},
        ]
        result, accepted, applied = apply_data_rules(metadata, rules, "main")
        self.assertTrue(accepted)
        self.assertEqual(result["artist"], "The Artist")
        self.assertEqual(result["title"], "LIVE: A SONG")
        self.assertEqual(applied, ["trim", "case", "prefix"])

    def test_drop_filter_rejects_metadata(self):
        rules = [{"id": "filter", "station_id": "*", "field": "title", "action": "drop_if_contains", "find_text": "sweeper", "priority": 1}]
        result, accepted, applied = apply_data_rules({"title": "Station Sweeper"}, rules, "main")
        self.assertFalse(accepted)
        self.assertEqual(applied, ["filter"])

    def test_station_specific_rules_do_not_leak(self):
        rules = [{"id": "only-main", "station_id": "main", "field": "artist", "action": "uppercase", "priority": 1}]
        result, accepted, applied = apply_data_rules({"artist": "Artist"}, rules, "hd2")
        self.assertTrue(accepted)
        self.assertEqual(result["artist"], "Artist")
        self.assertEqual(applied, [])

    def test_replace_and_truncate(self):
        rules = [
            {"id": "replace", "station_id": "*", "field": "title", "action": "replace", "find_text": "Explicit", "replace_text": "Clean", "priority": 1},
            {"id": "limit", "station_id": "*", "field": "title", "action": "truncate", "max_length": 9, "priority": 2},
        ]
        result, accepted, _ = apply_data_rules({"title": "Explicit Version"}, rules)
        self.assertTrue(accepted)
        self.assertEqual(result["title"], "Clean Ver")


if __name__ == "__main__":
    unittest.main()
