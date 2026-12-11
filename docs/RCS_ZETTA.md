# RCS Zetta integration

Radio Metadata includes a dedicated TCP receiver for the **RCS Zetta Lite Now Playing Export** format. Zetta sends one XML document per TCP connection. The receiver selects the log event marked `Status="CURRENT"` and maps its asset metadata to the selected Radio Metadata station.

## Configure Radio Metadata

1. Add an input and select **RCS Zetta Lite Now Playing (TCP XML push)**.
2. Enter an input name and the destination station ID used by your Radio Metadata outputs.
3. Choose a TCP listening port (default: `3602`). Use a different port for each independent Zetta export.
4. Save the input. The listener starts automatically when the input is enabled.
5. Allow the selected TCP port from the Zetta workstation through the server's LAN firewall. Keep it restricted to trusted networks; do not expose the metadata listener to the public internet.

## Configure RCS Zetta

1. In Zetta, open **Configuration → System → Now Playing Export**. In newer versions this may be named **Live Metadata**.
2. Add an export and enable **Active**.
3. Select the station whose metadata should be sent.
4. Select a Zetta workstation that remains online and can reach the Radio Metadata server.
5. Set **Format** to **Zetta Lite** and **Data Encoding** to **UTF8**.
6. Set **Device** to **TCP**.
7. Enter the Radio Metadata server's LAN IP address or host name and the listening port configured above.
8. Set **Connection Style** to **Close connection after each message**.
9. Save the configuration, then start or restart **Now Playing Export** in the selected workstation's Zetta Startup Manager.

The export can send a message on a song change. Allow a track change after setup to verify delivery.

## Metadata mapping

The receiver uses the current `LogEvent` and its child `Asset` attributes:

| Zetta Lite field | Radio Metadata field |
|---|---|
| `Asset/@Title` | Title |
| `Asset/@Artist1`, `Artist2`, etc. | Artist (joined in numeric order) |
| `Asset/@Album1`, `Album2`, etc. | Album (joined in numeric order) |
| `Asset/@TotalLength` | Duration in seconds |
| `LogEvent/@Duration` | Duration fallback (seconds or MM:SS) |
| `Asset/@AssetTypeName` or `@Type` | Asset type |
| `LogEvent/@StartTime` or `@ScheduledTime` | Played timestamp (timezone-aware values only) |

Only the event marked `Status="CURRENT"` is processed; queued or `READY` events are not mistaken for the current song. The listener accepts one XML message per connection and enforces a 64 KiB message limit and a five-second idle timeout. UTF-8 and XML-declared encodings supported by Python's XML parser are accepted.

## Scope and verification

- This connector receives now-playing metadata; it does not control Zetta playout or transmit audio/RF.
- The dedicated TCP receiver implements the documented Zetta Lite export workflow.
- The newer ZettaCloud Live Metadata feature can send HTTP GET/POST with ZettaCloud JSON or Zetta XML bodies. That is a separate transport/schema and is not claimed by this TCP connector.
- Automated tests use a representative Zetta Lite XML fixture. A live RCS Zetta installation has not yet been used for end-to-end verification.
- TCP listeners bind to the configured server interface (default `0.0.0.0`, configurable with `RADIO_METADATA_BIND_HOST`). Firewall the chosen port to trusted Zetta workstations.

## References

- [RCS Zetta: Now-Playing Song Data Setup](https://www.mediarealm.com.au/articles/metaradio-rcs-zetta-nowplaying/) — Zetta Lite XML over TCP setup and service activation.
- [RCS Zetta Lite XML example](https://pira.cz/forum/index.php?topic=935.0) — example with CURRENT and READY LogEvents and Asset attributes.
- [RCS Director: Live Metadata](https://help.director.rcsworks.com/Organization/Stations/Station_Control_Panel/Playout_Settings/Live_Metadata.htm) — newer ZettaCloud JSON/XML delivery by HTTP.
