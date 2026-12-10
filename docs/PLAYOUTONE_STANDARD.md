# PlayoutONE Standard integration

Radio Metadata supports PlayoutONE Standard (free) through the **Text File** metadata output in PlayoutONE Monitor. This is a separate connector from the PlayoutONE Pro MetaRadio TCP/XML push connector.

## Configure PlayoutONE Standard

1. Open **PlayoutONE Monitor** and select the station's **Station Settings → Metadata Outputs**.
2. Add a **Text File** output.
3. Set the output folder and filename so that the resulting file is available at the path configured in Radio Metadata.
4. Set the output format to this exact single-line template:

   `%%Artist%%|||%%Title%%|||%%Album%%|||%%AirtimeUTC%%`

5. Save the output and confirm that Monitor updates the file when the current item changes.

The template uses only fields documented as available in PlayoutONE Standard: Artist, Title, Album, and AirtimeUTC. The field separator is `|||` by default. If you change it in Monitor, enter the same separator in Radio Metadata.

## Configure Radio Metadata

Add **PlayoutONE Standard (Monitor text file)**:

- **Destination station ID:** the station/output identifier that should receive the metadata.
- **Monitor Text File output path:** absolute path to the file created by Monitor.
- **Template field separator:** `|||` unless you changed the template.

Set the polling interval to suit the station's needs. The file must be readable by the Radio Metadata service account. If PlayoutONE Standard and Radio Metadata run on different computers, share the Windows output folder and mount that share on the Radio Metadata host; enter the mounted Linux path.

The reader accepts a UTF-8 text file up to 64 KiB and reads its first non-empty line. It maps artist, title, album, and the optional UTC airtime timestamp into the shared metadata pipeline and song history. If the timestamp is absent or invalid, the receive time is used.

## What this connector does not do

- It does not use the PlayoutONE Pro MetaRadio TCP/XML output.
- It does not connect to or control the PlayoutONE audio engine.
- It does not transmit audio or RF.
- It does not infer unsupported Standard-only metadata fields such as duration, type, artwork, or DJ from undocumented file formats.

## Verification status

Automated tests cover file reading, field mapping, custom separators, UTF-8 BOM handling, invalid/missing files, missing titles, and input validation. Tests use representative text-file fixtures. A live PlayoutONE Standard installation has not yet been used for end-to-end interoperability verification.

## Official references

- [PlayoutONE Standard — free radio automation software](https://aiir.com/playoutonestandard/)
- [Aiir: Setting up metadata outputs in Monitor](https://support.aiir.com/article/1101-metadata-outputs-in-monitor) — documents the Text File output and its formatting.
- [Aiir: Formatting PlayoutONE metadata](https://support.aiir.com/article/424-formatting-metadata) — identifies which metadata tags are available in PlayoutONE Standard.
