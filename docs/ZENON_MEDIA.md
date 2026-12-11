# Zenon Media Nowplaying Playlist Export

Radio Metadata includes a dedicated HTTP XML push receiver for Zenon Media's **Nowplaying Playlist Export**. Zenon is configured to send its playlist export using Web POST. The documented workflow uses an XML template generated for the receiving integration; the XML element names and item layout are therefore configurable rather than assumed to be universal.

## Configure Zenon Media

1. In Radio Metadata, add an input and choose **Zenon Media Nowplaying Playlist Export (XML POST)**.
2. Save the input and copy the generated endpoint and token. The token is shown only once; rotate it from the input card if it is lost.
3. In Zenon Media, open or create a **Nowplaying Playlist Export**.
4. Set the destination to **Web POST** and enter the Radio Metadata endpoint. Add the token as a query parameter named `token`, or send it as an HTTP Bearer token if the Zenon version supports custom headers.
5. Set the content type to `application/xml`. If the Zenon export uses `multipart/form-data`, Radio Metadata also accepts an XML form field.
6. Paste or configure the XML template for the connection and enable the export.

Use HTTPS and keep the token private. Do not expose the receiver to untrusted networks.

## Configure XML mapping

The Zenon export template is connection-specific. In the Radio Metadata input form, configure:

- **Current playlist item XML path**: an ElementTree-compatible path locating the current item in the posted document. Use `.` when the document root itself is the current item, or a path such as `.//Current` when the template wraps the current item in a playlist.
- **XML field mapping**: a JSON object whose values are paths relative to the selected current item. The default example expects `./Artist` and `./Title`; replace these with the exact tag paths from your actual Zenon XML template.

Supported Radio Metadata mapping keys are `artist`, `title`, `album`, `art`, `duration`, `asset_type`, `dj`, and `next_title`. Title is required. Duration accepts seconds or a clock-style value such as `03:25`. Upcoming-item information is optional and should only be mapped when the posted template actually supplies it.

Example mapping for a template that has a `Current` item:

```json
{
  "artist": "./Artist",
  "title": "./Title",
  "album": "./Album",
  "duration": "./Duration",
  "art": "./Artwork",
  "asset_type": "./Type",
  "dj": "./Presenter",
  "next_title": "./NextTitle"
}
```

The example is illustrative, not a claim that every Zenon installation uses these element names.

## Receiver behavior and limits

- HTTP POST only; accepts `application/xml`, `text/xml`, and XML carried in `multipart/form-data`.
- Authenticates using a per-input random token; stores only its SHA-256 hash.
- Limits request bodies to 64 KiB.
- Maps the configured current item into the normalized station metadata model and dispatches it to configured outputs when the track changes.
- Does not control Zenon, modify its playlist, or transmit audio.
- Does not infer on-air state from upcoming playlist entries.

## Verification status

Automated tests cover XML parsing, configurable item and field paths, metadata mapping, duration conversion, authentication, invalid XML, missing title, payload limits, and input validation. The receiver implementation is tested with representative XML fixtures. A live Zenon Media installation and the station's own export template have not yet been tested; verify the configured paths against the actual posted XML before relying on it on-air.

Reference: [Visual Radio Assist — Zenon Media integration](https://visualradioassist.live/integrations/zenon-media) documents the Nowplaying Playlist Export Web POST workflow, XML template setup, and optional current-plus-upcoming playlist entries.
