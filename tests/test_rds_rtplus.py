import unittest

from app.rds.rtplus import RT_PLUS_AID, RTPlusError, build_rtplus_preview


class RTPlusPreviewTests(unittest.TestCase):
    def test_maps_artist_and_title_to_non_overlapping_character_ranges(self):
        result = build_rtplus_preview({"artist": "Eric Burdon", "title": "House of the rising sun"})
        self.assertEqual(result["aid"], f"0x{RT_PLUS_AID:04X}")
        self.assertEqual(result["radio_text"], "Eric Burdon - House of the rising sun")
        tags = {tag["content_type_name"]: tag for tag in result["tags"]}
        self.assertEqual(result["tagged_fields"], ["ITEM.ARTIST", "ITEM.TITLE"])
        self.assertEqual(result["radio_text"][tags["ITEM.ARTIST"]["start"]:tags["ITEM.ARTIST"]["start"] + tags["ITEM.ARTIST"]["length"] + 1], "Eric Burdon")
        title = tags["ITEM.TITLE"]
        self.assertEqual(result["radio_text"][title["start"]:title["start"] + title["length"] + 1], "House of the rising sun")
        self.assertEqual({tag["tag_slot"] for tag in result["tags"]}, {1, 2})

    def test_requires_title(self):
        with self.assertRaises(RTPlusError):
            build_rtplus_preview({"artist": "Artist"})

    def test_transliterates_unicode_before_calculating_positions(self):
        result = build_rtplus_preview({"artist": "Beyoncé", "title": "Café"})
        self.assertEqual(result["radio_text"], "Beyonce - Cafe")
        self.assertEqual(result["tags"][0]["value"], "Beyonce")

    def test_truncates_to_radio_text_limit_and_marks_untagged_field(self):
        result = build_rtplus_preview({"artist": "A" * 30, "title": "T" * 40})
        self.assertEqual(len(result["radio_text"]), 64)
        self.assertTrue(result["truncated"])
        self.assertEqual(result["tagged_fields"], ["ITEM.ARTIST"])
        self.assertIn("ITEM.TITLE", result["untagged_fields"])

    def test_long_tag_uses_first_tag_slot(self):
        result = build_rtplus_preview({"artist": "A" * 35, "title": "Track"})
        self.assertEqual(result["tags"][0]["tag_slot"], 1)

    def test_title_only_uses_single_tag(self):
        result = build_rtplus_preview({"title": "Instrumental"})
        self.assertEqual(len(result["tags"]), 1)
        self.assertEqual(result["tags"][0]["content_type_name"], "ITEM.TITLE")
        self.assertEqual(result["tags"][0]["start"], 0)


if __name__ == "__main__":
    unittest.main()
