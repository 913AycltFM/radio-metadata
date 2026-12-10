# OpenWeather input

Radio Metadata includes an **OpenWeather Current Weather API** input. It polls current conditions for a configured location and converts them into station metadata. This is a read-only weather source; it does not send weather data to OpenWeather.

## OpenWeather account and API key

1. Create or sign in to an account at [OpenWeather](https://openweathermap.org/).
2. Open the API keys section in your account and copy an API key.
3. Confirm that the Current Weather API is available under your account plan and that the key has finished activating.

The connector uses the documented Current Weather endpoint:

`https://api.openweathermap.org/data/2.5/weather`

OpenWeather's standard API authentication uses the `appid` query parameter. Requests are sent over HTTPS. The API key is stored in the private input configuration, is not returned in input listings, and is preserved when editing an input with the key field left blank.

## Find the location coordinates

The connector uses latitude and longitude rather than the legacy built-in city-name geocoder. OpenWeather recommends its Geocoding API for converting city names and postal codes to coordinates; the built-in geocoder on the Current Weather endpoint is deprecated.

Enter the coordinates for the station's weather location. Example coordinates for League City, Texas:

- Latitude: `29.5075`
- Longitude: `-95.0949`

These are example coordinates for configuring a location, not a location automatically inferred by Radio Metadata. Confirm the coordinates for the exact town or station location you intend to report.

## Configure the input

1. In Radio Metadata, open **Input Systems** and add an input.
2. Select **OpenWeather Current Weather API (polling)**.
3. Enter an input name, such as `League City Weather`.
4. Enter the destination station ID used by your Radio Metadata outputs.
5. Enter a descriptive weather location name.
6. Enter latitude and longitude.
7. Paste your OpenWeather API key.
8. Choose units: **Imperial** (Fahrenheit and mph), **Metric** (Celsius and m/s), or **Standard** (Kelvin and m/s).
9. Enter a language code, such as `en`.
10. Set the polling interval. Choose an interval that fits your OpenWeather account's request limits; a five-minute interval is a sensible starting point for a station weather segment.
11. Select **Test connection**, then save when current conditions are received.

The API key is required when creating the input. When editing a saved input, leave the key field blank to retain the existing key.

## Metadata mapping

The connector maps the current response into Radio Metadata as follows:

| OpenWeather value | Radio Metadata field |
| --- | --- |
| Weather description and current temperature | Title |
| Resolved city and country | Artist |
| Feels-like temperature, humidity, wind speed | Album / description |
| Weather condition icon | Artwork |
| Weather condition group | Program format |
| Location label | Program name |
| Current observed timestamp | Received timestamp |
| Weather asset marker | Asset type (`Weather`) |

For example, the title may look like `Clear sky · 82.4°F` and the artist/location field may show `League City, US`. Actual values come from the API response.

The weather condition icon is taken from OpenWeather's documented icon code and displayed using its icon URL. The connector does not invent forecasts or alerts; it reports the current conditions returned by the Current Weather endpoint.

## Troubleshooting

- **401 / invalid API key:** check the key in your OpenWeather account and allow for activation time after creating it.
- **429 / rate limit:** reduce the polling frequency and review the limits for your API plan.
- **No current condition:** verify that the coordinates point to a supported location and that the API response contains current weather data.
- **Incorrect temperature units:** check the selected units. Imperial returns Fahrenheit and mph; Metric returns Celsius and m/s.
- **Connection errors:** confirm outbound HTTPS access to `api.openweathermap.org`.

## Free-plan and API scope

The connector uses the Current Weather API endpoint, not One Call API 3.0 or the newer paid/usage-metered One Call 4.0 timeline services. OpenWeather's available endpoints, free usage allowances, and account limits are determined by OpenWeather and may change. Radio Metadata itself does not add a license, trial, or paid activation requirement.

## Limitations and verification

- This input reports current conditions only. It does not currently import forecast timelines, historical weather, minute-by-minute precipitation, or official weather alerts.
- Coordinates are configured manually; the connector does not call a geocoding service.
- Automated tests cover current-weather parsing, imperial and metric units, API-key handling, rate-limit and authorization errors, configuration validation, and secret redaction.
- Tests do not verify a live OpenWeather account or guarantee that a particular account plan has access to the endpoint.
- Weather metadata is descriptive content. It does not transmit audio or RF.

## Official references

- [OpenWeather — Current Weather Data API](https://openweathermap.org/api/current)
- [OpenWeather — API guide and authentication](https://openweathermap.org/guide)
- [OpenWeather — Geocoding API](https://openweathermap.org/api/geocoding-api)
- [OpenWeather — FAQ and account/API key information](https://openweathermap.org/faq)
