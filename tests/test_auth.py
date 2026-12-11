import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main
from app.database import initialize_database


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.environment = patch.dict(os.environ, {
            "RADIO_METADATA_DB": os.path.join(self.temp.name, "auth.sqlite3"),
            "RADIO_METADATA_TESTING": "0",
        })
        self.environment.start()
        initialize_database()
        self.client_context = TestClient(main.app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        self.environment.stop()
        self.temp.cleanup()

    def test_first_run_setup_protects_dashboard_and_api(self):
        response = self.client.get("/", follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/login")
        dashboard = self.client.get("/dashboard", follow_redirects=False)
        self.assertEqual(dashboard.status_code, 303)
        self.assertEqual(dashboard.headers["location"], "/login")

        setup = self.client.post("/api/auth/setup", json={
            "username": "stationadmin",
            "password": "A-strong-password-2026",
        })
        self.assertEqual(setup.status_code, 200, setup.text)
        self.assertIn("radio_metadata_session", setup.cookies)

        protected = self.client.get("/api/settings")
        self.assertEqual(protected.status_code, 200)
        root_redirect = self.client.get("/", follow_redirects=False)
        self.assertEqual(root_redirect.status_code, 303)
        self.assertEqual(root_redirect.headers["location"], "/dashboard")
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        frontend = self.client.get("/static/app.js")
        self.assertEqual(frontend.status_code, 200)
        self.assertIn("function navigate", frontend.text)
        legacy_paths = (
            "/InputSystems", "/OutputSystems", "/MergeData", "/MessageScheduler",
            "/InputScheduling", "/DataRules", "/ArtworkLibrary", "/SongHistory",
            "/LiveOverrides", "/RadioText", "/RDS", "/RDSOutputs",
            "/SystemLogs", "/Settings",
        )
        for path in legacy_paths:
            page = self.client.get(path)
            self.assertEqual(page.status_code, 200, path)
            self.assertIn("Radio Metadata", page.text)

        dashboard_paths = (
            "/dashboard", "/Input_Systems", "/Output_Systems", "/Merge_Data",
            "/Message_Scheduler", "/Input_Scheduling", "/Data_Rules",
            "/Artwork_Library", "/Song_History", "/Live_Overrides",
            "/RadioText", "/RDS", "/RDS_Outputs", "/System_Logs", "/Settings",
        )
        access_hosts = (
            "203.0.113.25",
            "192.168.86.68",
            "metadata.example.com",
        )
        for host in access_hosts:
            for path in dashboard_paths:
                with self.subTest(host=host, path=path):
                    page = self.client.get(path, headers={"host": host}, follow_redirects=False)
                    self.assertEqual(page.status_code, 200, f"{host}{path}: {page.text}")
                    self.assertIn("Radio Metadata", page.text)
        unknown = self.client.get("/NotARealPage")
        self.assertEqual(unknown.status_code, 404)

        logout = self.client.post("/api/auth/logout")
        self.assertEqual(logout.status_code, 200)
        denied = self.client.get("/api/settings")
        self.assertEqual(denied.status_code, 401)

    def test_setup_is_one_time(self):
        payload = {"username": "stationadmin", "password": "A-strong-password-2026"}
        self.assertEqual(self.client.post("/api/auth/setup", json=payload).status_code, 200)
        again = self.client.post("/api/auth/setup", json=payload)
        self.assertEqual(again.status_code, 409)

    def test_login_rejects_wrong_password(self):
        self.client.post("/api/auth/setup", json={
            "username": "stationadmin",
            "password": "A-strong-password-2026",
        })
        self.client.post("/api/auth/logout")
        response = self.client.post("/api/auth/login", json={
            "username": "stationadmin",
            "password": "not-the-correct-password",
        })
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
