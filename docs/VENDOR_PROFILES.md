# Configurable vendor integration profiles

Radio Metadata now includes one configurable vendor-profile input covering these six targets:

- Arrakis APEX / APEX Cloud
- Dalet Galaxy
- Genesys
- iAutomate Radio
- Live365
- Radio.Cloud

This is a transport adapter, not a claim that each vendor has a verified native protocol. Choose the vendor profile and connect it through an interface that the vendor documents or the station has explicitly configured:

1. **File** — poll a local or mounted JSON/XML export. Map JSON dotted paths or XML element paths to Radio Metadata fields.
2. **HTTP / HTTPS** — poll a documented JSON/XML endpoint. Supports GET, configured response format, bearer/basic authentication, and custom headers.
3. **TCP** — poll a documented TCP service that returns one newline-terminated UTF-8 JSON object per connection. The host, port, and field mapping are supplied by the station.

All transports use the existing metadata normalization, song-history, merge, rules, and output-dispatch pipeline. File-based durations accept numeric seconds, `M:SS`, and `H:MM:SS` values. Polling uses the configured 1–300 second interval. The test-connection action reads one sample without recording it in song history.

## Important compatibility boundary

A vendor profile becomes a working station integration only when its selected transport and field mapping match the real vendor export. Radio Metadata does not invent vendor endpoints, ports, credentials, XML paths, TCP framing, or private player APIs.

Current public documentation still does not establish a stable external now-playing interface for every target:

- Arrakis APEX public product material describes streaming-provider metadata delivery, not a third-party consumer endpoint.
- Dalet Galaxy WebService3 exposes GraphQL metadata operations, but the public schema located does not establish a current-on-air playout operation.
- Genesys and iAutomate Radio have historical compatibility references but no public payload specification located.
- Live365 documents sending metadata into its encoder; this profile does not reverse that direction or scrape the Live365 player.
- Radio.Cloud displays now-playing information in its dashboard, but a public external consumer interface has not been established.

Use the file mode when the station can produce a documented export; use HTTP or TCP only when the vendor or station setup provides the exact endpoint/protocol and sample payload. For an unsupported or unavailable export, the connector will report a clear connection/field-mapping error rather than fabricate track data.

## Field mapping

The mapping is a JSON object. `title` is required; supported optional fields are `artist`, `album`, `art`, `duration`, `asset_type`, `dj`, `listeners`, and `next_title`.

Example JSON mapping:

```json
{
  "artist": "now_playing.artist",
  "title": "now_playing.title",
  "album": "now_playing.album",
  "duration": "now_playing.duration"
}
```

Example XML mapping:

```json
{
  "artist": "NowPlaying/Current/Artist",
  "title": "NowPlaying/Current/Title",
  "album": "NowPlaying/Current/Album"
}
```

These paths are examples only. Replace them with the exact paths in the station's generated file or API response.