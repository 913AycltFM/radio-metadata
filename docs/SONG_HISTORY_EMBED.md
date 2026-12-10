# Searchable Song History Embed

Radio Metadata exposes a public, read-only history endpoint for each station and a
responsive HTML page that can be placed in a website iframe.

## Embed URL

Replace `YOUR_STATION_ID` with the station ID used by Radio Metadata:

```text
https://metadata.example.com/static/history-embed.html?station_id=YOUR_STATION_ID
```

Optional parameters:

- `limit`: number of rows per page (1–100; default 20).
- The visitor can search artist, title, and album directly in the widget.

Example iframe:

```html
<iframe
  src="https://metadata.example.com/static/history-embed.html?station_id=YOUR_STATION_ID&limit=20"
  width="100%"
  height="560"
  loading="lazy"
  title="Station song history">
</iframe>
```

## Public API

`GET /api/public/history/{station_id}?q=search-term&limit=20&offset=0`

The response contains the station ID, matching row count, total matches, pagination
values, and track entries. Search is limited to artist, title, and album. Station IDs
are validated and all query values are parameterized; the endpoint is read-only.

The existing administrator endpoint also accepts `q`, `limit`, `offset`, and
`station_id` query parameters at `GET /api/history`.

## Privacy and deployment

The public endpoint intentionally exposes only the configured station's song-history
metadata and artwork URLs. Do not store private listener information in song-history
fields. The embed and API are served from the same Radio Metadata origin, so no
third-party CORS configuration is required.
