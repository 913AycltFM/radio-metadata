# Rivendell PAD integration

Radio Metadata has a dedicated **Rivendell Program Associated Data (PAD)** input. It connects as a TCP client to Rivendell's native JSON PAD feed and continuously receives current/next metadata updates.

## Configure Radio Metadata

1. In **Input Systems**, add an input and select **Rivendell PAD (TCP JSON feed)**.
2. Enter the Rivendell host name or LAN IP address reachable from the Radio Metadata server.
3. Select the PAD port:
   - `34289` — standard JSON PAD feed (default).
   - `34290` — extended JSON PAD feed.
4. Select the destination station ID used by your Radio Metadata outputs.
5. Enable the extended-feed checkbox only if Rivendell is configured to provide the extended PAD interface.
6. Save the input. The connector opens a persistent TCP connection and reconnects automatically after a disconnect.

The Radio Metadata server initiates the connection to Rivendell. Allow the server's address through the Rivendell host firewall for the selected TCP port. Do not expose this feed to the public internet.

## Configure Rivendell

Rivendell emits PAD JSON over TCP port `34289`. The optional extended interface is available on port `34290`; it provides additional upcoming `next` events and is enabled with the `ExtendedNextPadEvents=` directive in the `[Tuning]` section of `rd.conf`.

1. Confirm the Rivendell host is running a version with the JSON PAD interface.
2. Confirm the Rivendell PAD service is listening on TCP port `34289`.
3. If using the extended feed, enable `ExtendedNextPadEvents=` in the `[Tuning]` section of `rd.conf`, then use port `34290` in Radio Metadata.
4. Ensure the Radio Metadata server can route to the Rivendell host and connect to the chosen port.
5. In RDAdmin, confirm the relevant audio groups are enabled for Now & Next data; only groups configured to transmit PAD data will produce the corresponding metadata events.

No PyPAD script or custom export file is required for this native JSON feed.

## Metadata mapping

The connector consumes each JSON document's `padUpdate` object.

| Rivendell PAD field | Radio Metadata field |
|---|---|
| `padUpdate.now.title` | Title |
| `padUpdate.now.artist` | Artist |
| `padUpdate.now.album` | Album |
| `padUpdate.now.length` | Duration (Rivendell milliseconds converted to seconds) |
| `padUpdate.now.cartType` / `groupName` | Asset type |
| `padUpdate.now.startDateTime` (fallback: `padUpdate.dateTime`) | Playback timestamp |
| `padUpdate.next.title` | Next title |
| `padUpdate.onairFlag` (also accepts `onAirFlag`) | On-air state |
| `padUpdate.now.cartNumber` / `cutNumber` | Cart and cut identifiers |
| `padUpdate.now.userDefined` | DJ / user-defined metadata |

Timestamps with timezone offsets are normalized to UTC. If the source omits a timezone-aware timestamp, Radio Metadata uses the receive time. The stream parser accepts consecutive JSON documents, including documents split across TCP packets, and enforces a 64 KiB per-document limit and a 256 KiB unparsed-buffer limit.

## Scope and verification

- This is a native PAD JSON TCP client, not the Rivendell Web API, RML control protocol, or audio transport.
- The extended feed is a selectable port setting. Radio Metadata currently maps the current item and primary next title; it does not yet expose the additional upcoming-event queue from the extended feed.
- Automated tests cover the official `onairFlag` spelling, the legacy `onAirFlag` alias, field mapping, duration/timestamp conversion, split UTF-8 TCP payloads, multiple consecutive JSON documents, and connection delivery using a representative PAD fixture.
- A live Rivendell installation has not yet been used for end-to-end verification.

## References

- [Rivendell Operations Guide — Program Associated Data](https://opsguide.rivendellaudio.org/html/chapter.pad.html) — JSON PAD format, TCP ports 34289/34290, PyPAD overview, and extended-feed configuration.
- [Rivendell Wiki — Now Playing text-file setup](https://rivendellaudio.wiki/index.php/How_to_get_now_playing_information_into_a_text_file) — PyPAD file writer and Now & Next group setup.
