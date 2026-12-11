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

### Radio Metadata support boundary

The **Generic File → XML** route above is the supported NexGen workflow today. Radio Metadata does not currently have a dedicated NexGen TCP-IP XML listener, NexGen HTTP Export receiver, or NexGen Standard TCP parser. Do not configure NexGen to send to the RCS Zetta listener or assume its XML structure matches Zetta Lite.

A dedicated TCP receiver can be added safely once a representative NexGen XML export is available or the vendor publishes a complete schema/framing specification. For HTTP Export, implementation must match the actual configured query parameter and encoding. A Standard TCP parser must be a separate mode with configurable field and record separators. No sample payload or undocumented fixed schema has been invented here.

### Updated references

- [Media Realm — RCS NexGen Now-Playing Song Data Setup](https://www.mediarealm.com.au/articles/metaradio-rcs-nexgen-nowplaying/) — documents XML over TCP-IP and the XML file fallback, including the NexGen export field selections.
- [Media Realm — Exporting Now-Playing Data from RCS NexGen](https://www.mediarealm.com.au/articles/exporting-now-playing-data-rcs-nexgen/) — documents XML HTTP Export and its URL, CGI script, and query-variable configuration.
- [Futuri — NexGen Now Playing Export](https://futurimedia.freshdesk.com/support/solutions/articles/44001304363-advanced-automation-integration-now-playing-from-nexgen-futuri-streaming-) — documents a NexGen XML TCP-IP export configured for a Futuri destination; its destination ports and credentials are specific to that Futuri integration and must not be reused as Radio Metadata defaults.
