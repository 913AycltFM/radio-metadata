import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app import main


class RDSProfileAPITests(unittest.IsolatedAsyncioTestCase):
    async def test_station_identifier_is_saved_for_new_profile(self):
        item = main.RDSProfile(station_name="Example FM", pi_code="AB12")
        with patch.object(main, "save_rds_profile", return_value={"station_id": "example_fm"}) as save:
            result = await main.update_rds_profile("example_fm", item)
        self.assertEqual(result["profile"]["station_id"], "example_fm")
        save.assert_called_once()
        self.assertEqual(save.call_args.args[0]["station_id"], "example_fm")

    async def test_rejects_unsafe_station_identifier(self):
        item = main.RDSProfile(station_name="Example FM")
        with self.assertRaises(HTTPException) as raised:
            await main.update_rds_profile("../example", item)
        self.assertEqual(raised.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
