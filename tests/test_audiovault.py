import unittest

from app.main import parse_audiovault_event


class AudioVaultParserTests(unittest.TestCase):
    def test_audio_vault_92_field_names(self):
        parsed = parse_audiovault_event(
            "CutID=12345; Type=MUS; ArtistName=AC-DC; SongTitle=Back In Black; Duration=03:58;"
        )
        self.assertEqual(parsed["artist"], "AC-DC")
        self.assertEqual(parsed["title"], "Back In Black")
        self.assertEqual(parsed["duration"], 238)
        self.assertEqual(parsed["asset_type"], "MUS")
        self.assertEqual(parsed["cut_id"], "12345")

    def test_audio_vault_10_field_names(self):
        parsed = parse_audiovault_event(
            "Name=12345; Category=MUS; Artist=AC-DC; Title=Back In Black; Duration=00:03:58;"
        )
        self.assertEqual(parsed["artist"], "AC-DC")
        self.assertEqual(parsed["title"], "Back In Black")
        self.assertEqual(parsed["duration"], 238)
        self.assertEqual(parsed["asset_type"], "MUS")
        self.assertEqual(parsed["cut_id"], "12345")

    def test_rejects_event_without_title(self):
        with self.assertRaisesRegex(ValueError, "SongTitle or Title"):
            parse_audiovault_event("Artist=Example Artist; Duration=00:03:00;")


if __name__ == "__main__":
    unittest.main()
