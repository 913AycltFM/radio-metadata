import unittest

from app.metadata.merge import merge_metadata


class MetadataMergeTests(unittest.TestCase):
    def test_field_priorities_can_select_different_sources(self):
        sources = [
            {"id": "automation", "artist": "Studio Artist", "title": "Studio Title", "album": ""},
            {"id": "stream", "artist": "Stream Artist", "title": "Stream Title", "album": "Album"},
        ]
        merged = merge_metadata(sources, {
            "artist": ["stream", "automation"],
            "title": ["automation", "stream"],
            "album": ["automation", "stream"],
        })
        self.assertEqual(merged["artist"], "Stream Artist")
        self.assertEqual(merged["title"], "Studio Title")
        self.assertEqual(merged["album"], "Album")
        self.assertEqual(merged["field_sources"]["album"], "stream")

    def test_empty_or_placeholder_values_fall_through(self):
        sources = [
            {"id": "primary", "artist": "Unknown Artist", "title": ""},
            {"id": "backup", "artist": "A Real Artist", "title": "A Real Song"},
        ]
        merged = merge_metadata(sources, {"artist": ["primary", "backup"], "title": ["primary", "backup"]})
        self.assertEqual(merged["artist"], "A Real Artist")
        self.assertEqual(merged["title"], "A Real Song")

    def test_fallback_is_used_when_no_source_has_value(self):
        merged = merge_metadata(
            [{"id": "one", "artist": ""}],
            {"artist": ["one"]},
            {"artist": "Station ID"},
        )
        self.assertEqual(merged["artist"], "Station ID")
        self.assertEqual(merged["field_sources"]["artist"], "fallback")

    def test_npr_program_details_survive_merge(self):
        merged = merge_metadata([
            {
                "id": "npr", "artist": "Performer", "title": "Track",
                "program_name": "Morning Classical", "program_format": "Classical",
                "program_id": "program-1",
            },
            {"id": "automation", "artist": "Performer", "title": "Track"},
        ])
        self.assertEqual(merged["program_name"], "Morning Classical")
        self.assertEqual(merged["program_format"], "Classical")
        self.assertEqual(merged["program_id"], "program-1")

    def test_openweather_details_survive_merge(self):
        merged = merge_metadata([{
            "id": "weather", "artist": "League City, US", "title": "Clear sky · 82°F",
            "asset_type": "Weather", "temperature": 82, "weather_condition": "clear sky",
            "humidity": 68, "wind_speed": 7.5, "weather_location": "League City, US",
        }])
        self.assertEqual(merged["asset_type"], "Weather")
        self.assertEqual(merged["temperature"], 82)
        self.assertEqual(merged["weather_condition"], "clear sky")
        self.assertEqual(merged["humidity"], 68)
        self.assertEqual(merged["wind_speed"], 7.5)
        self.assertEqual(merged["weather_location"], "League City, US")

    def test_unknown_priority_source_is_skipped(self):
        merged = merge_metadata(
            [{"id": "one", "title": "Song One"}],
            {"title": ["missing", "one"]},
        )
        self.assertEqual(merged["title"], "Song One")


if __name__ == "__main__":
    unittest.main()
