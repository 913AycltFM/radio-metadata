# RCS NexGen integration

Radio Metadata can read RCS NexGen's XML now-playing export through the existing **Generic File** input. This uses NexGen's documented XML export rather than assuming an undocumented private API or a fixed XML schema.

## Configure NexGen

1. Sign in to NexGen with an administrator account.
2. Open **Config → Station**, select the station, and choose **Edit**.
3. In **Format Configuration**, open **Export**.
4. Select an unused export-format slot.
5. Enable the export and choose **XML** as its format.
6. Configure NexGen to write the XML export to a file. Choose the export destination path and the fields required by your station.
7. Save the configuration and restart the appropriate NexGen Audio Server process if required by your installation.

The NexGen export setup also supports a TCP destination. Some installations have difficulty sending TCP data to third-party receivers. The documented file-export route is the fallback described here.

## Configure Radio Metadata

1. In Radio Metadata, add an input and select **Generic File**.
2. Set **File format** to **XML**.
3. Enter the absolute path to the XML file produced by NexGen. The Radio Metadata service account must be able to read it.
4. Configure the XML field mapping using the element paths present in your actual NexGen export:
   - `artist` → artist element path
   - `title` → title element path (required)
   - `duration` → length-in-seconds element path (optional)
   - `asset_type` → song category element path (optional)
5. Save the input and use **Test connection** to verify that Radio Metadata can read the current title.

NexGen's documented standard export fields include Title, Artist, Length in Seconds, Song Category, Audio Number, Cut Number, Date, and Time. The exact XML element names and nesting can vary with the export format and station configuration. Inspect a real exported XML file and map its actual element paths; do not assume that the example field labels are literal XML tags.

## File access across computers

If NexGen and Radio Metadata run on different computers, place the export in a shared folder accessible to the Radio Metadata host. For a Windows NexGen server and Linux Radio Metadata host, mount the Windows share and enter the mounted absolute path. Ensure the service account has read permission.

## Scope and verification

- This integration reads now-playing metadata; it does not control NexGen playout or transmit audio/RF.
- The Generic File reader supports XML element-path mapping and bounded file reads.
- Automated tests for the generic XML reader cover parsing and field mapping. A live NexGen installation and its actual export file have not yet been used for end-to-end verification.
- The documented NexGen TCP export is not represented as a dedicated Radio Metadata TCP connector in this guide. Use the XML file method unless a representative TCP payload is available for a separately tested adapter.

## References

- [RCS NexGen: Now-Playing Song Data Setup](https://www.mediarealm.com.au/articles/metaradio-rcs-nexgen-nowplaying/) — describes the NexGen XML export settings and the file-based fallback.
- [Exporting Now-Playing Data from RCS NexGen](https://www.mediarealm.com.au/articles/exporting-now-playing-data-rcs-nexgen/) — describes NexGen's XML export configuration.


## Additional export modes reviewed — 2026-12-11

The NexGen export dialog supports more than the file route:

- **XML → TCP-IP:** NexGen can send its configured XML export to a destination IP address and port. The published MetaRadio setup describes selecting Songs, exporting one next event, and mapping Title, Artist, Length in Seconds, Song Category, Audio Number, Cut Number, Date, and Time. It also notes that some NexGen installations have difficulty sending TCP data to third-party receivers.
- **XML → HTTP Export:** a published integration guide describes sending XML to a web server, with the destination URL, CGI script, and query-string variable configured in NexGen. This is a URL-encoded XML delivery workflow, not necessarily a raw XML HTTP POST.
- **Standard → TCP-IP:** NexGen can also send delimited fields with configured lead text and record separators. This is a separate format and must not be parsed as XML.

### RCS NexGen TCP/XML input in Radio Metadata

Radio Metadata now includes a dedicated **RCS NexGen Now Playing (TCP XML push)** input in addition to the Generic File fallback.

1. Add an input and select **RCS NexGen Now Playing (TCP XML push)**.
2. Enter a destination station ID and choose an unused TCP listening port. The Radio Metadata default is **3606**; this is an application default, not a NexGen-mandated port.
3. Configure an unused NexGen export slot under **Config → Station → Edit → Format Configuration → Export**.
4. Set **Active**, **XML**, **TCP-IP**, select **Songs**, and set **Export the next 1 event** as described in the published setup guide.
5. Enter the Radio Metadata server address and the port configured in the input.
6. In Radio Metadata, map the XML element paths to the title (required), artist, duration, and asset type as available. The form starts with suggested names such as Title, Artist, LengthInSeconds, and SongCategory; inspect an actual export and change these paths to match its real element names and nesting.
7. Save the input, allow the chosen TCP port from the NexGen Audio Server through the server firewall, then trigger a song change to verify delivery.

The receiver accepts one bounded XML document per connection (64 KiB maximum). It waits for the sender to close the connection, or processes received data after a five-second idle timeout. It validates that the mapped title exists before updating station metadata. XML field paths are configurable because the public setup material lists the NexGen export field choices but does not publish a canonical XML document or tag hierarchy.

**Important:** the published MetaRadio setup warns that some NexGen installations have trouble sending TCP data to third-party systems. If TCP delivery is unreliable, use the Generic File → XML method above. The dedicated receiver is implemented and automated fixture tests have been added; it has not been verified against a live NexGen system, and no CI test run has been confirmed for this change.

### Not implemented

- **XML → HTTP Export:** NexGen can send URL-encoded XML in a configured query parameter. Radio Metadata does not yet expose a NexGen-specific HTTP receiver for this delivery style.
- **Standard → TCP-IP:** this is a separate delimited text format with configurable lead text and field/record separators. It is not XML and is not accepted by the NexGen XML listener.

Do not configure NexGen to send to the RCS Zetta listener or assume its XML structure matches Zetta Lite.

### Updated references

- [Media Realm — RCS NexGen Now-Playing Song Data Setup](https://www.mediarealm.com.au/articles/metaradio-rcs-nexgen-nowplaying/) — documents XML over TCP-IP and the XML file fallback, including the NexGen export field selections.
- [Media Realm — Exporting Now-Playing Data from RCS NexGen](https://www.mediarealm.com.au/articles/exporting-now-playing-data-rcs-nexgen/) — documents XML HTTP Export and its URL, CGI script, and query-variable configuration.
- [Futuri — NexGen Now Playing Export](https://futurimedia.freshdesk.com/support/solutions/articles/44001304363-advanced-automation-integration-now-playing-from-nexgen-futuri-streaming-) — documents a NexGen XML TCP-IP export configured for a Futuri destination; its destination ports and credentials are specific to that Futuri integration and must not be reused as Radio Metadata defaults.
