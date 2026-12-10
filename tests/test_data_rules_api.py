import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class DataRulesApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"RADIO_METADATA_DB": os.path.join(self.temp.name, "rules.sqlite3")})
        self.env.start()
        self.client_context = TestClient(main.app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        self.env.stop()
        self.temp.cleanup()

    def payload(self):
        return {
            "station_id": "*",
            "name": "Normalize artist",
            "field": "artist",
            "action": "trim",
            "find_text": "",
            "replace_text": "",
            "value": "",
            "max_length": 0,
            "priority": 10,
            "enabled": True,
        }

    def test_rule_create_update_list_and_delete(self):
        created = self.client.post("/api/rules", json=self.payload())
        self.assertEqual(created.status_code, 200, created.text)
        rule_id = created.json()["rule"]["id"]

        listed = self.client.get("/api/rules")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["count"], 1)
        self.assertEqual(listed.json()["rules"][0]["name"], "Normalize artist")

        changed = self.payload()
        changed.update({"name": "Uppercase artist", "action": "uppercase", "priority": 5})
        updated = self.client.put(f"/api/rules/{rule_id}", json=changed)
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["rule"]["action"], "uppercase")
        self.assertEqual(updated.json()["rule"]["priority"], 5)

        deleted = self.client.delete(f"/api/rules/{rule_id}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get("/api/rules").json()["count"], 0)

    def test_preview_applies_matching_rules_and_reports_rule_ids(self):
        created = self.client.post("/api/rules", json=self.payload())
        self.assertEqual(created.status_code, 200, created.text)
        rule_id = created.json()["rule"]["id"]

        preview = self.client.post("/api/rules/preview", json={
            "station_id": "station-a",
            "metadata": {"artist": "  Example Artist  ", "title": "Example Song"},
        })
        self.assertEqual(preview.status_code, 200, preview.text)
        result = preview.json()
        self.assertTrue(result["preview_only"])
        self.assertTrue(result["accepted"])
        self.assertEqual(result["metadata"]["artist"], "Example Artist")
        self.assertIn(rule_id, result["applied_rule_ids"])

    def test_preview_reports_metadata_filtered_by_rule(self):
        rule = self.payload()
        rule.update({"name": "Block test artist", "action": "drop_if_equals", "value": "Blocked Artist"})
        created = self.client.post("/api/rules", json=rule)
        self.assertEqual(created.status_code, 200, created.text)

        preview = self.client.post("/api/rules/preview", json={
            "station_id": "station-a",
            "metadata": {"artist": "Blocked Artist", "title": "Example Song"},
        })
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertFalse(preview.json()["accepted"])

    def test_ascii_transliteration_action_is_available_in_api_and_preview(self):
        rule = self.payload()
        rule.update({"name": "ASCII title", "field": "title", "action": "ascii"})
        created = self.client.post("/api/rules", json=rule)
        self.assertEqual(created.status_code, 200, created.text)
        preview = self.client.post("/api/rules/preview", json={
            "station_id": "station-a",
            "metadata": {"artist": "Björk", "title": "Beyoncé — “Déjà Vu”"},
        })
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(preview.json()["metadata"]["title"], 'Beyonce - "Deja Vu"')

    def test_rejects_unsupported_field_and_action(self):
        invalid_field = self.payload()
        invalid_field["field"] = "station_name"
        self.assertEqual(self.client.post("/api/rules", json=invalid_field).status_code, 422)

        invalid_action = self.payload()
        invalid_action["action"] = "execute"
        self.assertEqual(self.client.post("/api/rules", json=invalid_action).status_code, 422)

    def test_duration_and_asset_type_fields_and_actions_are_supported(self):
        duration_rule = self.payload()
        duration_rule.update({"name": "Minimum track duration", "field": "duration", "action": "drop_if_less_than", "value": "30"})
        duration_response = self.client.post("/api/rules", json=duration_rule)
        self.assertEqual(duration_response.status_code, 200, duration_response.text)

        asset_rule = self.payload()
        asset_rule.update({"name": "Music only", "field": "asset_type", "action": "drop_if_not_in", "value": "music,song"})
        asset_response = self.client.post("/api/rules", json=asset_rule)
        self.assertEqual(asset_response.status_code, 200, asset_response.text)

        preview = self.client.post("/api/rules/preview", json={
            "station_id": "station-a",
            "metadata": {"title": "Station ID", "duration": 12, "asset_type": "sweeper"},
        })
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertFalse(preview.json()["accepted"])

    def test_update_missing_rule_returns_not_found(self):
        response = self.client.put("/api/rules/missing-rule", json=self.payload())
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
