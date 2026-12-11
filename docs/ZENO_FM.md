# Zeno.FM live metadata input

Radio Metadata can subscribe to a Zeno.FM station's live now-playing metadata feed using the Zeno metadata subscription endpoint.

## What this connector does

- Opens a persistent HTTPS Server-Sent Events (SSE) connection to one Zeno.FM station.
- Receives live metadata events and reconnects automatically after a disconnect.
- Maps the event's `streamTitle` value to artist and title. When the value is formatted as `Artist - Title`, the first separator is used to split the two fields. If no separator is present, the complete value is stored as the title.
- Records changed tracks in song history and sends changed metadata through the normal output pipeline.

This connector reads metadata only. It does not receive or relay the station's audio stream.

## Configure Zeno.FM

1. Open the station in Zeno.FM's broadcaster tools.
2. Open **Broadcast Settings** and locate the station's mount point.
3. Copy the mount point without the trailing `/source`. For example, if the mount point shown is `yn65fsaurfhvv/source`, enter `yn65fsaurfhvv`.
4. In Radio Metadata, open **Input Systems** and add **Zeno.FM live metadata (Server-Sent Events)**.
5. Enter a name, the destination station ID used by Radio Metadata, and the Zeno.FM mount point.
6. Save the input and leave it enabled. The application starts the live subscription automatically.

The connector builds this endpoint:

```text
https://api.zeno.fm/mounts/metadata/subscribe/{mount_point}
```

No Zeno API key or Radio Metadata webhook token is required for this public station metadata subscription.

## Metadata mapping and limitations

The Zeno.FM help page describes the metadata API as providing live station information, including the currently playing song, artist, and show/program details. It documents the subscription endpoint but does not publish a formal event JSON schema.

The current adapter uses the `streamTitle` JSON property observed in a public Zeno.FM SSE client implementation. It maps that value into artist/title when it contains `Artist - Title`. The public event example does not establish a stable schema for album, artwork, duration, DJ, listeners, or upcoming tracks, so this connector does not claim to populate those fields.

If Zeno changes the event format, the adapter may need an update. A sample event captured from the user's Zeno.FM station would allow additional verification.

## Connection behavior

- The connector maintains one live SSE connection per enabled Zeno.FM input.
- It reconnects automatically after network errors or a closed stream.
- Individual malformed or unsupported events are ignored and logged without stopping the service.
- Each SSE event is limited to 64 KiB.
- The station's mount point is stored as input configuration. The endpoint is always built against the official `api.zeno.fm` host.

## Verification status

Automated tests cover mount-point validation, endpoint construction, SSE event parsing, artist/title splitting, empty events, metadata history recording, and dispatch when the track changes.

The official Zeno.FM help page documents the metadata subscription endpoint. The `streamTitle` event property is based on a public community client rather than a vendor-published schema. Live interoperability with a broadcaster's actual Zeno.FM station has not yet been verified.

## References

- [Zeno.FM Help Center — What is the Metadata API?](https://help.zeno.fm/en/article/what-is-the-metadata-api-wh2c9s/)
- [Public Zeno.FM SSE client example](https://github.com/jailsonsb2/RadioPlayer-ZenoRadio)
