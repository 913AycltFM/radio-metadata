# RadioDJ input connector

## Current Radio Metadata support

Radio Metadata currently supports RadioDJ's **Now Playing Info plugin → File Export** as a local text-file input. The reader:

- Reads UTF-8 text (including a UTF-8 BOM).
- Uses the first non-empty line.
- Splits artist and title using a configurable separator (default: ` - `).
- Accepts a title-only line when artist is unavailable.
- Rejects missing, empty, or oversized files with a clear input error.
- Sends changed metadata through the normal history, merge, rules, and output pipeline.

This implementation is covered by automated fixture tests. It has not been tested against a live RadioDJ installation.

## Configure RadioDJ file export

1. In RadioDJ, open **Options → Plugins** and open **Playing Info – Now Playing Info Exporter**.
2. Open its **File Export** tab.
3. Choose a file path that the Radio Metadata service account can read. On a Linux Radio Metadata server, use a mounted Windows share or another shared directory; do not enter a Windows-only path such as `C:\\Program Files\\...` on the Linux server.
4. Choose a template file if you want to customize the exported text. RadioDJ's plugin documentation refers to the stream variables in the RadioDJ `Docs` folder.
5. Enable File Export and save the plugin settings.
6. In Radio Metadata, open **Input Systems → Add Input → RadioDJ**.
7. Enter the absolute Linux path to the exported text file. Leave the separator as ` - ` if the first line is `Artist - Title`, or enter the exact separator used by your template.
8. Save the input and confirm that the latest metadata updates when RadioDJ starts another track.

The file must be readable by the `radiometa` service account. For example, a shared folder can be mounted under `/mnt/radiodj/` and the input path set to `/mnt/radiodj/nowplaying.txt`. Ensure permissions allow the service to read the file.

## Supported file format

Default example:

```text
Artist Name - Track Title
```

If the export uses a different separator, configure the same separator in Radio Metadata, for example:

```text
Artist Name | Track Title
```

A title-only first line is also accepted:

```text
Station identification
```

The current file reader does not parse a full XML document or multiple metadata fields from the template; it reads the first line as text.

## Other RadioDJ export methods

RadioDJ's Now Playing Info plugin also documents **Web Export** (GET, GET CUSTOM, and POST) and **Serial Export**. The plugin can send a title string to a configured URL/device, and can include a password field. RadioDJ's public plugin documentation describes these capabilities, but Radio Metadata's dedicated RadioDJ connector does not yet provide a RadioDJ-specific Web Export receiver or serial receiver.

RadioDJ's network template export can also send XML over TCP/IP. MetaRadio's RadioDJ setup guide documents a TCP/IP XML template workflow. Radio Metadata does not yet implement that RadioDJ-specific TCP XML receiver. Do not point RadioDJ at a guessed port or assume that the existing generic TCP JSON input accepts RadioDJ XML.

These are planned compatibility extensions, not currently supported RadioDJ modes. The existing generic HTTP webhook or TCP JSON input should only be used when the RadioDJ export is explicitly configured to send a payload matching that input's documented format; do not assume the formats are interchangeable.

## Troubleshooting

- **File not found:** verify the absolute path on the Linux server, not the Windows automation PC.
- **Permission denied:** grant the `radiometa` service account read access to the mounted share and file.
- **Artist and title appear together:** set the Radio Metadata separator to exactly match the RadioDJ text template.
- **Title is empty:** make sure the first line of the file contains the current track title and is refreshed when tracks change.
- **Stale metadata:** confirm File Export is enabled and the configured file timestamp/content changes after a track transition.

## References

- [RadioDJ — Now Playing Info plugin](https://www.radiodj.ro/tutorials/now-playing-info-plugin.html) — official RadioDJ tutorial describing File Export, Web Export, serial output, template variables, and text encoding.
- [Media Realm — Configuring RadioDJ Now-Playing Song Data](https://www.mediarealm.com.au/articles/metaradio-radiodj-now-playing/) — documents RadioDJ's TCP/IP XML template setup for MetaRadio; this is a reference for a compatibility mode not yet implemented in Radio Metadata.
- [RadioDJ features](https://www.radiodj.ro/radiodj-features) — confirms the Now Playing plugin can export artist/title information to file, web, or serial.
