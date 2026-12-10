import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main


class ApplicationSettingsApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.settings = {
            "default_poll_interval_seconds": 20,
            "dashboard_refresh_seconds": 45,
        }

    def test_get_settings_returns_persisted_preferences(self):
        with patch("app.main.get_application_settings", return_value=self.settings):
            response = self.client.get("/api/settings")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["settings"], {**self.settings, "application_name": "Radio Metadata"})

    def test_update_settings_saves_valid_preferences(self):
        with patch("app.main.save_application_settings", return_value=self.settings) as save:
            response = self.client.put("/api/settings", json={"default_poll_interval_seconds": 20})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["settings"]["application_name"], "Radio Metadata")
        save.assert_called_once_with({"default_poll_interval_seconds": 20})

    def test_update_settings_accepts_https_artwork_fallback(self):
        value = "https://cdn.example.com/default.jpg"
        with patch("app.main.save_application_settings", return_value={**self.settings, "artwork_fallback_url": value}) as save:
            response = self.client.put("/api/settings", json={"artwork_fallback_url": value})
        self.assertEqual(response.status_code, 200, response.text)
        save.assert_called_once_with({"artwork_fallback_url": value})

    def test_update_settings_rejects_non_https_artwork_fallback(self):
        response = self.client.put("/api/settings", json={"artwork_fallback_url": "http://example.com/default.jpg"})
        self.assertEqual(response.status_code, 422)

    def test_update_settings_accepts_artwork_provider_priority(self):
        order = ["deezer", "itunes"]
        with patch("app.main.save_application_settings", return_value={**self.settings, "artwork_provider_order": order}) as save:
            response = self.client.put("/api/settings", json={"artwork_provider_order": order})
        self.assertEqual(response.status_code, 200, response.text)
        save.assert_called_once_with({"artwork_provider_order": order})

    def test_update_settings_rejects_duplicate_artwork_providers(self):
        response = self.client.put("/api/settings", json={"artwork_provider_order": ["itunes", "itunes"]})
        self.assertEqual(response.status_code, 422)

    def test_station_artwork_settings_can_be_saved_and_loaded(self):
        settings = {"station_id": "main_fm", "fallback_url": "https://cdn.example.com/main.jpg", "provider_order": ["deezer", "itunes"]}
        with patch("app.main.save_station_artwork_settings", return_value=settings) as save:
            response = self.client.put("/api/artwork/settings/main_fm", json={"fallback_url": settings["fallback_url"], "provider_order": settings["provider_order"]})
        self.assertEqual(response.status_code, 200, response.text)
        save.assert_called_once_with("main_fm", {"fallback_url": settings["fallback_url"], "provider_order": settings["provider_order"]})

    def test_station_artwork_settings_can_be_read(self):
        settings = {"station_id": "main_fm", "fallback_url": "", "provider_order": None}
        with patch("app.main.get_station_artwork_settings", return_value=settings), patch("app.main.get_application_settings", return_value=self.settings):
            response = self.client.get("/api/artwork/settings/main_fm")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["settings"], settings)

    def test_station_artwork_settings_reject_invalid_station_or_url(self):
        invalid_id = self.client.get("/api/artwork/settings/bad%20id")
        invalid_url = self.client.put("/api/artwork/settings/main_fm", json={"fallback_url": "http://example.com/cover.jpg"})
        self.assertEqual(invalid_id.status_code, 400)
        self.assertEqual(invalid_url.status_code, 422)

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

    def test_update_settings_cannot_change_application_name(self):
        with patch("app.main.save_application_settings", return_value=self.settings) as save:
            response = self.client.put("/api/settings", json={"application_name": "Changed Name", "dashboard_refresh_seconds": 60})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["settings"]["application_name"], "Radio Metadata")
        save.assert_called_once_with({"dashboard_refresh_seconds": 60})


if __name__ == "__main__":
    unittest.main()
