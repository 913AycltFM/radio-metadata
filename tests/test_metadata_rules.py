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

    def test_minimum_duration_filter(self):
        rules = [{"id": "min-duration", "station_id": "*", "field": "duration", "action": "drop_if_less_than", "value": "30", "priority": 1}]
        _, accepted_short, applied = apply_data_rules({"title": "Jingle", "duration": 12}, rules, "main")
        _, accepted_long, _ = apply_data_rules({"title": "Song", "duration": 180}, rules, "main")
        self.assertFalse(accepted_short)
        self.assertEqual(applied, ["min-duration"])
        self.assertTrue(accepted_long)

    def test_asset_type_allow_list_is_case_insensitive(self):
        rules = [{"id": "music-only", "station_id": "*", "field": "asset_type", "action": "drop_if_not_in", "value": "music, song", "priority": 1}]
        _, accepted_music, _ = apply_data_rules({"title": "Song", "asset_type": "MUSIC"}, rules, "main")
        _, accepted_sweeper, applied = apply_data_rules({"title": "Sweeper", "asset_type": "sweeper"}, rules, "main")
        self.assertTrue(accepted_music)
        self.assertFalse(accepted_sweeper)
        self.assertEqual(applied, ["music-only"])

    def test_ascii_transliteration_converts_accents_and_typographic_punctuation(self):
        rules = [{"id": "ascii-title", "station_id": "*", "field": "title", "action": "ascii", "priority": 1}]
        result, accepted, applied = apply_data_rules(
            {"title": "Beyoncé — “Déjà Vu” • Straße Æther…"},
            rules,
            "main",
        )
        self.assertTrue(accepted)
        self.assertEqual(result["title"], 'Beyonce - "Deja Vu" * Strasse AEther...')
        self.assertEqual(applied, ["ascii-title"])

    def test_ascii_transliteration_is_station_scoped(self):
        rules = [{"id": "ascii-main", "station_id": "main", "field": "artist", "action": "ascii", "priority": 1}]
        result, accepted, applied = apply_data_rules({"artist": "Björk"}, rules, "hd2")
        self.assertTrue(accepted)
        self.assertEqual(result["artist"], "Björk")
        self.assertEqual(applied, [])

    def test_missing_duration_does_not_trigger_minimum_filter(self):
        rules = [{"id": "min-duration", "station_id": "*", "field": "duration", "action": "drop_if_less_than", "value": "30", "priority": 1}]
        _, accepted, _ = apply_data_rules({"title": "Song"}, rules, "main")
        self.assertTrue(accepted)


if __name__ == "__main__":
    unittest.main()
