import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from app import main


class ScheduledMessageAPITests(unittest.IsolatedAsyncioTestCase):
    def valid_message(self):
        return main.ScheduledMessage(
            name="Station promo",
            station_id="station_a",
            artist="Example FM",
            title="Listen all morning",
            starts_at=datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
            ends_at=datetime(2026, 12, 10, 11, 0, tzinfo=timezone.utc),
        )

    async def test_create_message_persists_utc_schedule(self):
        item = self.valid_message()
        with patch.object(main, "save_scheduled_message", return_value={"id": "promo-1"}) as save:
            result = await main.create_message(item)
        self.assertEqual(result["message"]["id"], "promo-1")
        saved = save.call_args.args[0]
        self.assertEqual(saved["starts_at"], "2026-12-10T10:00:00+00:00")
        self.assertEqual(saved["station_id"], "station_a")

    async def test_rejects_end_before_start(self):
        item = main.ScheduledMessage(
            name="Invalid", title="Message",
            starts_at=datetime(2026, 12, 10, 11, 0, tzinfo=timezone.utc),
            ends_at=datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
        )
        with self.assertRaises(HTTPException) as raised:
            await main.create_message(item)
        self.assertEqual(raised.exception.status_code, 422)

    async def test_rejects_timezone_naive_schedule(self):
        with self.assertRaises(ValidationError):
            main.ScheduledMessage(
                name="No timezone", title="Message",
                starts_at=datetime(2026, 12, 10, 10, 0),
                ends_at=datetime(2026, 12, 10, 11, 0),
            )

    async def test_rejects_unsafe_station_identifier(self):
        with self.assertRaises(ValidationError):
            main.ScheduledMessage(
                name="Unsafe", station_id="../station", title="Message",
                starts_at=datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
                ends_at=datetime(2026, 12, 10, 11, 0, tzinfo=timezone.utc),
            )


if __name__ == "__main__":
    unittest.main()
