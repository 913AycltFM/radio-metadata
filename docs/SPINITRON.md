# Spinitron v2 API input

Radio Metadata includes a read-only polling connector for the latest logged spin from a station's Spinitron account.

## Configure

1. In Spinitron, open **Admin → Automation & API** and copy the station API key.
2. In Radio Metadata, add an input and select **Spinitron v2 API (recent spins · polling)**.
3. Enter a destination station ID used by Radio Metadata outputs and paste the API key.
4. Keep the poll interval at 30 seconds or longer, then use **Test connection** before saving.

The connector calls `GET https://spinitron.com/api/spins?count=1` with `Authorization: Bearer YOUR_API_KEY`. It reads the first object in the API response's `items` array. Artist maps to artist, song to title, and release to album. The spin start timestamp and timezone are retained in the returned metadata.

## Scope and limitations

- Read-only: this connector does not create, edit, or delete Spinitron spins.
- The API key is stored in the private input configuration, omitted from normal input-list responses, and preserved when editing without entering a replacement.
- Spinitron's API key is station-scoped. It accesses only the station associated with that key.
- The API demo caches spin responses for 30 seconds; Radio Metadata enforces a minimum 30-second poll interval.
- A recent spin is the latest item logged by Spinitron. It is not proof that the song is still on air at the moment Radio Metadata polls.
- Automated tests use mocked API responses. A real station API key is required to verify access and actual station data.

## References

- [Spinitron v2 API documentation](https://spinitron.github.io/v2api)
- [Spinitron API demo and source](https://spinitron.com/v2-api-demo/)
- [Spinitron API demo client](https://github.com/spinitron/v2-api-demo/blob/master/app/SpinitronApiClient.php)
- [Spinitron recent spins example](https://github.com/spinitron/v2-api-demo/blob/master/www/recent.php)
