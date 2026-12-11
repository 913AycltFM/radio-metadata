# BSI OpX integration

Radio Metadata includes a dedicated reader for the XML PAD file exported by BSI OpX.

## Configure OpX

1. Open **OpX Audio Server → Settings → Data**.
2. Enable **PAD Output**.
3. Select **File Name** and choose the XML export path.
4. Configure the PAD fields that OpX should include. OpX overwrites the selected XML file whenever PAD data changes. See the [official BSI OpX Installation and Configuration Guide, section 4.3.10 (pages 115–116)](https://www.bsiusa.com/PDF/OpX_Instruction_Manual.pdf#page=115).

## Configure Radio Metadata

1. Open **Input Systems** and add **BSI OpX**.
2. Enter the destination station ID.
3. Enter the absolute path to the XML file. The file must be readable by the Radio Metadata service account.
4. Set the polling interval.
5. Review the XML field mapping and adjust the element paths to match your OpX export.

## XML field mapping

The OpX manual confirms that the export is XML, and lists PAD fields such as TITLE, ARTIST, and LENGTH. It does not publish a complete fixed XML element hierarchy, so mapping is configurable. The default mapping is:

```json
{
  "artist": "ARTIST",
  "title": "TITLE",
  "duration": "LENGTH",
  "album": "ALBUM"
}
```

Paths are relative to the XML root, support slash-separated nested elements, and ignore XML namespaces. The mapped **title** element is required. Duration accepts seconds, milliseconds, or `HH:MM:SS`.

## Direct IP output status

The OpX manual also documents sending PAD data to an IP address and port. However, the Data settings section does not specify the network transport (TCP or UDP), message framing, or exact network payload format. Radio Metadata therefore does **not** claim support for direct OpX IP push yet. That path can be added once BSI documents the protocol or a real capture confirms it.

## Verification status

Automated tests use representative XML fixtures to verify file polling, field mapping, duration normalization, history capture, and metadata dispatch. Live compatibility has not been tested against an OpX installation; confirm the element paths against a station-generated export before production use.
