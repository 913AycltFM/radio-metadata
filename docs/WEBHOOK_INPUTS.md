# HTTP Webhook Inputs

Radio Metadata can receive now-playing metadata from automation systems and other services through authenticated HTTP webhooks. This is a push connector: the sender posts a JSON document whenever the current metadata changes.

## Create an input

1. Open **Inputs** in the Radio Metadata web interface.
2. Select **Add Input**.
3. Choose **HTTP webhook (push)**.
4. Enter an input name and a station ID. Station IDs may contain letters, numbers, dots, underscores, and hyphens.
5. Save the input.
6. Copy the endpoint and bearer token shown after saving. The token is displayed only once. Use **Rotate token** to invalidate it and generate a replacement.

The input's token is stored as a SHA-256 hash. It is not returned by the inputs listing API.

## Request

Send an HTTPS POST to the endpoint shown in the Inputs page. Authenticate with either:

- `Authorization: Bearer YOUR_TOKEN`
- `X-Radio-Metadata-Token: YOUR_TOKEN`

Set `Content-Type: application/json`.

Example JSON:

```json
{
  "artist": "Example Artist",
  "title": "Example Song",
  "album": "Example Album",
  "artwork_url": "https://example.com/cover.jpg",
  "duration": 215,
  "is_live": false,
  "dj": null,
  "listeners": 24,
  "next_title": "Next Song",
  "played_at": "2026-12-10T17:30:00Z"
}
```

Required field: `title`.

Optional fields:

| Field | Type | Description |
| --- | --- | --- |
| `artist` | string | Artist or source name |
| `album` | string | Album or subtitle |
| `artwork_url` | URL string | HTTP(S) artwork URL |
| `duration` | integer | Track duration in seconds |
| `is_live` | boolean | Whether a live show is on air |
| `dj` | string or null | Presenter / DJ name |
| `listeners` | integer or null | Current listener count |
| `next_title` | string | Upcoming title |
| `played_at` | ISO 8601 timestamp | Timestamp with a timezone offset |

## Example sender

```bash
curl -X POST "https://RADIO-METADATA-HOST/api/webhooks/INPUT_ID" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"artist":"Example Artist","title":"Example Song","album":"Example Album","duration":215}'
```

A successful request returns `accepted: true` and indicates whether the metadata changed. Duplicate artist/title values are accepted but do not create duplicate history entries or trigger another output dispatch.

## Reverse proxy authentication

If the dashboard is protected by HTTP Basic Authentication at Nginx or another reverse proxy, exempt only the webhook path from that outer login. The webhook endpoint has its own per-input bearer token. For Nginx, place a location like this inside the HTTPS server block, before the general application location:

```nginx
location ^~ /api/webhooks/ {
    auth_basic off;
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Keep the rest of the dashboard and API protected by the outer authentication layer. Do not disable authentication for the entire `/api/` path.

## Limits and security

- Maximum request body: 64 KiB.
- Only JSON requests are accepted.
- The endpoint requires the per-input secret token.
- Disabled or deleted inputs stop accepting events.
- Rotating a token immediately invalidates the previous token.
- Use HTTPS in production and keep the token private. Do not put it in a URL or browser-side public code.

Webhook metadata is recorded in song history and enters the same metadata rules, scheduled-message overrides, and enabled output delivery pipeline as other inputs.
