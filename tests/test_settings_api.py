import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class ApplicationSettingsApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.settings = {
            "application_name": "Radio Metadata",
            "default_poll_interval_seconds": 20,
            "dashboard_refresh_seconds": 45,
        }

    def test_get_settings_returns_persisted_preferences(self):
        with patch("app.main.get_application_settings", return_value=self.settings):
            response = self.client.get("/api/settings")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["settings"], self.settings)

    def test_update_settings_saves_valid_preferences(self):
        with patch("app.main.save_application_settings", return_value=self.settings) as save:
            response = self.client.put("/api/settings", json=self.settings)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["settings"], self.settings)
        save.assert_called_once_with(self.settings)

    def test_update_settings_accepts_https_artwork_fallback(self):
        value = "https://cdn.example.com/default.jpg"
        with patch("app.main.save_application_settings", return_value={**self.settings, "artwork_fallback_url": value}) as save:
            response = self.client.put("/api/settings", json={"artwork_fallback_url": value})
        self.assertEqual(response.status_code, 200, response.text)
        save.assert_called_once_with({"artwork_fallback_url": value})

    def test_update_settings_rejects_non_https_artwork_fallback(self):
        response = self.client.put("/api/settings", json={"artwork_fallback_url": "http://example.com/default.jpg"})
        self.assertEqual(response.status_code, 422)

    def test_update_settings_accepts_one_second_poll_interval(self):
        settings = {**self.settings, "default_poll_interval_seconds": 1}
        with patch("app.main.save_application_settings", return_value=settings) as save:
            response = self.client.put("/api/settings", json=settings)
        self.assertEqual(response.status_code, 200, response.text)
        save.assert_called_once_with(settings)

    def test_update_settings_rejects_invalid_intervals(self):
        invalid = {**self.settings, "default_poll_interval_seconds": 0}
        response = self.client.put("/api/settings", json=invalid)
        self.assertEqual(response.status_code, 422)


    def test_delete_rds_profile_removes_profile(self):
        with patch("app.main.delete_rds_profile", return_value=True) as remove:
            response = self.client.delete("/api/rds/example_fm")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"deleted": True, "station_id": "example_fm"})
        remove.assert_called_once_with("example_fm")

    def test_delete_missing_rds_profile_returns_404(self):
        with patch("app.main.delete_rds_profile", return_value=False):
            response = self.client.delete("/api/rds/example_fm")
        self.assertEqual(response.status_code, 404)

    def test_update_settings_rejects_blank_application_name(self):
        invalid = {**self.settings, "application_name": "   "}
        response = self.client.put("/api/settings", json=invalid)
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
