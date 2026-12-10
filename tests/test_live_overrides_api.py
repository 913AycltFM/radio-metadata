import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from app import main


class LiveOverrideAPITests(unittest.IsolatedAsyncioTestCase):
    def valid_override(self):
        return main.LiveOverride(
            name="Emergency announcement",
            station_id="station_a",
            artist="Example FM",
            title="Severe weather information",
            album="Station announcement",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )

    async def test_create_live_override_saves_immediately(self):
        item = self.valid_override()
        expected = {
            "id": "override-1",
            "name": item.name,
            "station_id": item.station_id,
            "artist": item.artist,
            "title": item.title,
            "album": item.album,
            "artwork_url": "",
            "expires_at": item.expires_at.isoformat(),
            "enabled": True,
        }
        with patch.object(main, "save_live_override", return_value=expected) as save:
            result = await main.create_live_override(item)
        self.assertEqual(result["override"]["id"], "override-1")
        self.assertEqual(save.call_args.args[0]["station_id"], "station_a")
        self.assertTrue(save.call_args.args[0]["enabled"])

    async def test_rejects_expiry_in_the_past(self):
        item = main.LiveOverride(
            name="Expired", title="Do not air",
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
        with self.assertRaises(HTTPException) as raised:
            await main.create_live_override(item)
        self.assertEqual(raised.exception.status_code, 422)

    async def test_rejects_timezone_naive_expiry(self):
        with self.assertRaises(ValidationError):
            main.LiveOverride(
                name="Invalid", title="Message",
                expires_at=datetime(2026, 12, 10, 12, 0),
            )

    async def test_rejects_unsafe_station_identifier(self):
        with self.assertRaises(ValidationError):
            main.LiveOverride(
                name="Invalid", station_id="../station", title="Message",
            )


if __name__ == "__main__":
    unittest.main()
