# PlayoutONE Pro integration

Radio Metadata includes a dedicated TCP push listener for the PlayoutONE Pro **MetaRadio** metadata output. PlayoutONE Monitor connects to Radio Metadata and sends an XML metadata message; Radio Metadata does not poll PlayoutONE and does not control playout or audio.

## Configure PlayoutONE Monitor

1. Open **Station Settings → Metadata Outputs → Meta Radio** in PlayoutONE Monitor.
2. Set the destination address to the IP address or DNS name of the Radio Metadata server.
3. Set the destination TCP port to the port configured on the matching Radio Metadata input (default **3601**).
4. Apply the configuration and trigger a metadata update from PlayoutONE.

The TCP port is an incoming integration port, not a public web port. Allow it through the server firewall only from the PlayoutONE Monitor host or trusted LAN. Do not expose this unauthenticated XML listener to the public internet.

## Configure Radio Metadata

Add **PlayoutONE Pro MetaRadio (TCP XML push)**:

- **Destination station ID:** the Radio Metadata station/output identifier that should receive the metadata.
- **TCP listening port:** default 3601; valid range 1024–65535. Each PlayoutONE input must use a unique port.
- **XML field mapping:** JSON object mapping Radio Metadata fields to XML element paths. The default paths are illustrative; adjust them to the actual XML message emitted by your PlayoutONE installation.

Supported mapping keys: `artist`, `title` (required), `album`, `art`, `duration`, `asset_type`, `dj`, and `next_title`. Paths are namespace-tolerant and use slash-separated element names, for example `Track/Title`. Duration accepts seconds, milliseconds, or `HH:MM:SS`.

The listener binds to `0.0.0.0` by default. Set `RADIO_METADATA_BIND_HOST` to a specific interface address if the listener should bind more narrowly. Restart the service after changing this environment setting.

## Message handling and limits

- One XML document is accepted per TCP connection.
- Maximum message size is 64 KiB; an idle connection times out after five seconds.
- Invalid XML and messages without a mapped title are rejected and logged.
- Accepted metadata enters the shared now-playing/history/dispatch pipeline immediately.
- The listener starts and stops with the Radio Metadata application and tracks enabled PlayoutONE inputs dynamically.
- This integration carries metadata only; it does not transmit audio or RF.

## Verification status

Automated tests cover XML field mapping, duration normalization, invalid/missing title handling, TCP receipt, metadata dispatch, and input configuration. These tests use representative XML fixtures. A live PlayoutONE Pro Monitor installation has not yet been used for end-to-end interoperability verification. The exact XML field paths must be confirmed against a real message from the station's PlayoutONE installation before production use.

## References

- [PlayoutONE documentation](https://www.playoutone.com/)
- [MetaRadio product and supported integrations](https://www.mediarealm.com.au/products/metaradio/)
