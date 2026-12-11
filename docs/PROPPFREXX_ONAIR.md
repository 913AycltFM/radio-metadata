# ProppFrexx OnAir integration

Radio Metadata supports ProppFrexx OnAir through its documented event/command system and the `EXEC_WRITE_FILE` command. This connector reads a text file that ProppFrexx updates when the streaming song title changes. It is separate from PlayoutONE, PlayIt Live, and the generic file input.

## Configure ProppFrexx OnAir

1. Create a folder that both ProppFrexx and the Radio Metadata service can access.
2. In ProppFrexx OnAir, open **General Settings → Events/Commands**.
3. Select the **Streaming.OnSongTitleChange** event and add an `EXEC_WRITE_FILE` control command.
4. Use a single-line command like the following, replacing the path with your actual output path:

   `EXEC_WRITE_FILE C:\RadioMetadata\nowplaying.txt|nd|${plstrackartistcurrent}|||${plstracktitlecurrent}|||${plstrackalbumcurrent}|||${effectivestart}`

5. Save the event assignment and confirm the text file updates when the current streaming title changes.

The command uses ProppFrexx track macros documented in the User Manual appendix:

- `${plstrackartistcurrent}` — current track artist
- `${plstracktitlecurrent}` — current track title
- `${plstrackalbumcurrent}` — current track album
- `${effectivestart}` — event start date/time

The `EXEC_WRITE_FILE` command and `Streaming.OnSongTitleChange` event are documented by the ProppFrexx developer. The example uses the `nd` write option from the developer's example command. Keep the delimiter `|||` unchanged unless you also change the Radio Metadata separator.

## Configure Radio Metadata

Add **ProppFrexx OnAir (event-driven text file)**:

- **Destination station ID:** the station identifier that should receive the metadata.
- **Now Playing output file path:** the absolute path to the file written by ProppFrexx, as visible to the Radio Metadata host.
- **Field separator:** `|||` by default.

If ProppFrexx and Radio Metadata run on different computers, share the Windows output folder and mount that share on the Radio Metadata host. Enter the mounted absolute Linux path. Ensure the service account can read the file.

The reader accepts UTF-8 text up to 64 KiB, reads the first line, and maps artist, title, album, and an optional timezone-aware timestamp. ProppFrexx's documented `${effectivestart}` example is a local date/time without a timezone offset, so Radio Metadata uses its receive time for history when the exported timestamp is not timezone-aware.

## Scope and limitations

- This is a file-based metadata input, not an audio or playout control integration.
- It does not transmit audio or RF.
- It does not connect to the ProppFrexx GPIO Extension Service or control-command interface directly.
- The documented track macros used here do not provide artwork or a next-track field in this template.
- An empty file is reported as no current track; configure ProppFrexx's event assignments to write the file at the desired title-change events.

## Verification status

Automated tests cover representative output files, field mapping, custom separators, UTF-8 BOM handling, empty/missing files, and input validation. A live ProppFrexx OnAir installation has not yet been used for end-to-end interoperability verification.

## Official references

- [ProppFrexx OnAir User Manual v4.0 — Track/Playlist Macros](https://www.radio42.com/proppfrexx/download/ProppFrexx%20ONAIR%20UserManual%20v4.0.pdf) — appendix documents the track macros used by this connector.
- [ProppFrexx developer forum — EXEC_WRITE_FILE and Streaming.OnSongTitleChange](https://www.radio42.com/proppfrexx/forum/viewtopic.php?p=20097) — developer guidance for generating a now-playing text file.
- [ProppFrexx developer forum — EXEC_WRITE_FILE example and event behavior](https://www.radio42.com/proppfrexx/forum/viewtopic.php?p=5464) — further guidance on file updates and track events.
