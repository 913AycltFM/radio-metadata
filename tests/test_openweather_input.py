import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from app import main


class OpenWeatherInputTests(unittest.TestCase):
    def test_invalid_json_configuration_returns_offline_error(self):
        source = dict(self.source, input_config="{invalid")
        result = asyncio.run(main.read_openweather_input(AsyncMock(), source, record_history=False))
        self.assertFalse(result["online"])
        self.assertIn("invalid JSON", result["error"])

    def test_non_object_configuration_returns_clear_error(self):
        source = dict(self.source, input_config="[]")
        result = asyncio.run(main.read_openweather_input(AsyncMock(), source, record_history=False))
        self.assertFalse(result["online"])
        self.assertIn("JSON object", result["error"])

    def setUp(self):
        self.source = {
            "id": "weather-league-city",
            "name": "League City Weather",
            "input_type": "openweather",
            "base_url": "https://api.openweathermap.org/data/2.5/weather",
            "station_shortcode": "",
            "station_id": "main_fm",
            "input_config": json.dumps({
                "weather_api_key": "test-openweather-key",
                "weather_location": "League City, Texas",
                "weather_latitude": 29.5075,
                "weather_longitude": -95.0949,
                "weather_units": "imperial",
                "weather_language": "en",
            }),
        }

    def make_response(self, payload, status=200):
        return httpx.Response(
            status, json=payload,
            request=httpx.Request("GET", "https://api.openweathermap.org/data/2.5/weather"),
        )

    def test_reads_current_weather_and_maps_station_metadata(self):
        client = AsyncMock()
        client.get.return_value = self.make_response({
            "name": "League City",
            "sys": {"country": "US"},
            "weather": [{"id": 800, "main": "Clear", "description": "clear sky", "icon": "01d"}],
            "main": {"temp": 82.4, "feels_like": 85.1, "humidity": 68},
            "wind": {"speed": 7.5, "deg": 180},
            "dt": 1796940000,
        })
        result = asyncio.run(main.read_openweather_input(client, self.source, record_history=False))
        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["title"], "Clear sky · 82.4°F")
        self.assertEqual(result["artist"], "League City, US")
        self.assertEqual(result["asset_type"], "Weather")
        self.assertEqual(result["program_name"], "Weather — League City, US")
        self.assertEqual(result["weather_condition"], "clear sky")
        self.assertEqual(result["temperature"], 82.4)
        self.assertEqual(result["humidity"], 68)
        self.assertEqual(result["wind_speed"], 7.5)
        self.assertEqual(result["art"], "https://openweathermap.org/img/wn/01d@2x.png")
        args, kwargs = client.get.await_args
        self.assertEqual(args[0], self.source["base_url"])
        self.assertEqual(kwargs["params"]["appid"], "test-openweather-key")
        self.assertEqual(kwargs["params"]["lat"], 29.5075)
        self.assertEqual(kwargs["params"]["lon"], -95.0949)
        self.assertEqual(kwargs["params"]["units"], "imperial")
        self.assertEqual(kwargs["headers"]["Accept"], "application/json")

    def test_supports_metric_units(self):
        source = {**self.source, "input_config": json.dumps({
            **json.loads(self.source["input_config"]), "weather_units": "metric"
        })}
        client = AsyncMock()
        client.get.return_value = self.make_response({
            "name": "Paris", "weather": [{"main": "Rain", "description": "light rain"}],
            "main": {"temp": 18.5}, "sys": {"country": "FR"},
        })
        result = asyncio.run(main.read_openweather_input(client, source, record_history=False))
        self.assertTrue(result["online"], result.get("error"))
        self.assertEqual(result["title"], "Light rain · 18.5°C")
        self.assertEqual(client.get.await_args.kwargs["params"]["units"], "metric")

    def test_missing_key_does_not_make_request(self):
        source = {**self.source, "input_config": json.dumps({
            **json.loads(self.source["input_config"]), "weather_api_key": ""
        })}
        client = AsyncMock()
        result = asyncio.run(main.read_openweather_input(client, source, record_history=False))
        self.assertFalse(result["online"])
        self.assertIn("API key", result["error"])
        client.get.assert_not_awaited()

    def test_handles_invalid_api_key(self):
        client = AsyncMock()
        client.get.return_value = self.make_response({"message": "Invalid API key"}, status=401)
        result = asyncio.run(main.read_openweather_input(client, self.source, record_history=False))
        self.assertFalse(result["online"])
        self.assertIn("rejected the API key", result["error"])

    def test_redacts_api_key_from_unexpected_http_errors(self):
        client = AsyncMock()
        client.get.return_value = httpx.Response(500, json={"message": "server error"}, request=httpx.Request("GET", self.source["base_url"], params={"appid": "test-openweather-key"}))
        result = asyncio.run(main.read_openweather_input(client, self.source, record_history=False))
        self.assertFalse(result["online"])
        self.assertNotIn("test-openweather-key", result["error"])
        self.assertIn("[redacted]", result["error"])

    def test_handles_rate_limit(self):
        client = AsyncMock()
        client.get.return_value = self.make_response({"message": "limit"}, status=429)
        result = asyncio.run(main.read_openweather_input(client, self.source, record_history=False))
        self.assertFalse(result["online"])
        self.assertIn("rate limit", result["error"])

    def test_rejects_non_object_system_location_data(self):
        client = AsyncMock()
        client.get.return_value = self.make_response({
            "name": "League City",
            "sys": ["not", "an", "object"],
            "weather": [{"main": "Clear", "description": "clear sky"}],
            "main": {"temp": 80},
        })
        result = asyncio.run(main.read_openweather_input(client, self.source, record_history=False))
        self.assertFalse(result["online"])
        self.assertIn("invalid system/location object", result["error"])

    def test_rejects_missing_weather_condition(self):
        client = AsyncMock()
        client.get.return_value = self.make_response({"weather": [], "main": {"temp": 80}})
        result = asyncio.run(main.read_openweather_input(client, self.source, record_history=False))
        self.assertFalse(result["online"])
        self.assertIn("no current weather condition", result["error"])

    def test_input_configuration_requires_key_and_coordinates(self):
        base = {
            "name": "Weather", "input_type": "openweather",
            "weather_api_key": "test-key", "weather_location": "League City, Texas",
            "weather_latitude": 29.5075, "weather_longitude": -95.0949,
            "weather_units": "imperial", "weather_language": "en",
            "station_id": "main_fm",
        }
        model = main.InputCreate(**base)
        self.assertEqual(model.input_type, "openweather")
        missing_key = main.InputCreate(**{**base, "weather_api_key": ""})
        with self.assertRaises(main.HTTPException):
            asyncio.run(main.create_input(missing_key))
        with self.assertRaises(Exception):
            main.InputCreate(**{**base, "weather_latitude": 95})
        with self.assertRaises(Exception):
            main.InputCreate(**{**base, "base_url": "https://example.com/weather"})

    def test_create_saves_weather_configuration(self):
        item = main.InputCreate(
            name="League City Weather", input_type="openweather",
            weather_api_key="test-key", weather_location="League City, Texas",
            weather_latitude=29.5075, weather_longitude=-95.0949,
            weather_units="imperial", weather_language="en", station_id="main_fm",
        )
        payload = main.input_payload(item)
        self.assertEqual(payload["base_url"], "https://api.openweathermap.org/data/2.5/weather")
        config = json.loads(payload["input_config"])
        self.assertEqual(config["weather_api_key"], "test-key")
        self.assertEqual(config["weather_units"], "imperial")
        self.assertEqual(config["weather_location"], "League City, Texas")


if __name__ == "__main__":
    unittest.main()
