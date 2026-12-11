# Icecast metadata input

## Overview

The Icecast input polls the Icecast server's machine-readable status JSON endpoint and reads now-playing metadata from one selected active mountpoint. It is an **inbound read** integration: Radio Metadata reads metadata that the source client has already sent to Icecast. It does not send metadata updates back to Icecast; that is a separate output integration.

## Configure the Icecast server

1. Confirm the Icecast server is running and the desired mountpoint is active.
2. Confirm the server exposes its JSON statistics endpoint, normally:
   `http://icecast-host:8000/status-json.xsl`
   Use HTTPS if your server provides it.
3. From the Radio Metadata host, open the endpoint or request it with an HTTP client. The response should be JSON with an `icestats` object and a `source` entry for each active mountpoint.
4. Confirm the selected mountpoint's source entry includes a non-empty `title` value. If the source sends separate `artist` and `title` fields, Radio Metadata uses those. If only `title` is present and it is formatted as `Artist - Track Title`, Radio Metadata splits at the first ` - ` separator.
5. Make sure the endpoint is reachable from the Radio Metadata server. If the Icecast server is behind a firewall or reverse proxy, allow the Radio Metadata host to reach this read-only status endpoint.

Icecast's official documentation describes `/status-json.xsl` as its JSON statistics endpoint (available since Icecast 2.4.0) and recommends machine-readable JSON or raw XML rather than scraping the human-facing HTML status page. Some installations may remove or customize the JSON XSL file; if the endpoint returns 404 or non-JSON content, enable/install the endpoint for that server or use a supported JSON endpoint provided by the operator. Radio Metadata's current Icecast input expects JSON; it does not parse the raw XML `/admin/stats` response.

## Add the input in Radio Metadata

1. Open **Input Systems** and choose **Add Input**.
2. Select **Icecast** as the connector type.
3. Enter a descriptive input name, such as `Icecast Main`.
4. Enter the full status JSON URL, including the path, for example `https://radio.example.com:8443/status-json.xsl`.
5. Enter the exact mountpoint, including its leading slash, for example `/main.mp3`. The mountpoint is case-sensitive and must match the active source entry.
6. Choose a polling interval from 1 to 300 seconds, then save the input.

The status URL is the JSON statistics endpoint, **not** the audio stream URL and not the metadata-update endpoint. Do not enter `/admin/metadata` or `/admin/metadata.xsl` as the input URL; those endpoints are used to write metadata and belong to the separate Icecast output workflow.

## Fields read

- `artist` — explicit source `artist` field, or parsed from a combined `title` value.
- `title` — source `title` field, with the artist prefix removed when split from `Artist - Track Title`.
- `album` — source `album` field when present.
- `artwork` — source `artwork` or `art` field when present.
- `listeners` — source listener count when present and numeric.

The selected mountpoint is matched against the source's `mount`, `mountpoint`, or path portion of `listenurl`. The connector accepts Icecast's `source` object form and its list-of-sources form. Missing listener counts do not invalidate otherwise valid track metadata.


## Icecast 2.5 compatibility note

The current dedicated Radio Metadata input is implemented for the legacy `/status-json.xsl` response shape. That endpoint remains the documented JSON statistics interface for Icecast 2.4.x, but Icecast 2.5 deprecates it and introduces `/admin/publicstats` (JSON form commonly exposed as `/admin/publicstats.json`) as its replacement. Icecast 2.5 also changes the track metadata statistics: `display-title` replaces the legacy `title` and `artist` fields.

**Do not assume the current connector supports Icecast 2.5's new endpoint or response schema.** Until a dedicated parser and fixtures are added, use the legacy endpoint only where the server actually provides it, or use a station-configured Generic HTTP/JSON input if the public-stats response can be mapped safely. The generic input must not be given administrator credentials or an endpoint that exposes private server statistics. The current Icecast connector does not support the authenticated admin event feed.

A future compatibility update should add a separate, explicit Icecast 2.5 public-stats mode, normalize its documented mount/source structure and `display-title` field, and test no-source, one-source, multiple-source, and missing-metadata responses. The event feed should be evaluated separately rather than assumed equivalent to periodic status polling.

## Troubleshooting

- **Mountpoint is not currently active:** verify the exact mountpoint spelling and confirm the source is connected. The connector only reads active mounts listed in the status response.
- **No current song title metadata:** confirm the encoder/source client is sending ICY stream metadata and that the selected mount has a non-empty `title`.
- **404 or invalid JSON:** check that the configured URL points to the server's actual `/status-json.xsl` endpoint and that the file is installed/enabled. Some operators remove optional XSL endpoints.
- **Authentication or access denied:** configure the server or reverse proxy to permit the Radio Metadata host to read the status endpoint. The current dedicated Icecast input does not expose separate username/password or bearer-token fields.
- **Response too large:** the connector rejects status responses larger than 256 KiB.

The connector records a new song-history item when the observed now-playing metadata changes. Its connection status reflects whether the selected mount is active and has a current title; it does not measure audio levels or verify that the stream is audible.

## Input versus output

Icecast also provides an administrative metadata-update endpoint, commonly `/admin/metadata` (and the legacy XSL form `/admin/metadata.xsl`). That endpoint lets an external program **write** metadata to a mountpoint. It is not the read endpoint used by this input. Configure an Icecast output separately when Radio Metadata should send metadata to an Icecast server.

## References

- [Icecast server statistics documentation](https://www.icecast.org/docs/icecast-latest/server_stats/) — JSON statistics endpoint, source fields, and warning against scraping the HTML status interface.
- [Icecast admin interface documentation](https://icecast.org/docs/icecast-trunk/admin_interface/) — documents the separate administrative metadata-update operation.
- [Icecast 2.4.1 server statistics](https://icecast.org/docs/icecast-2.4.1/server-stats.html) — documents the `artist` and `title` source statistics fields.
