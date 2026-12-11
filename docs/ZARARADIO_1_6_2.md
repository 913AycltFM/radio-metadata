# ZaraRadio 1.6.2 integration

Radio Metadata reads the current item exported by ZaraRadio 1.6.2 to `CurrentSong.txt`. ZaraRadio writes this file when the currently playing item changes. The connector can interpret the current item as a media-file path with ID3 tags, or parse a predictable filename format.

## Configure ZaraRadio 1.6.2

1. Open **Tools → Options**.
2. Select **General**.
3. Find **CurrentSong file output** and choose an output folder.
4. Save the options.
5. Start playback and confirm that `CurrentSong.txt` appears and changes as the on-air item changes.

ZaraRadio also has a separate **Log** options page where logging can be enabled and a log folder selected. The initial Radio Metadata connector reads the current-song file; it does not yet parse ZaraRadio historical log files.

## Configure Radio Metadata

1. Add an input and choose **ZaraRadio 1.6.2 CurrentSong.txt**.
2. Enter a name and destination station ID.
3. Enter the absolute path to `CurrentSong.txt` as seen by the Radio Metadata server.
4. Select the text format:
   - **ID3 tags from current media file** — the first line of `CurrentSong.txt` must identify a media file accessible to the Radio Metadata server. Mutagen reads its title, artist (or album artist), and album tags.
   - **Filename: Title - Artist** — the media filename (without its extension) must contain title, then the configured separator, then artist.
   - **Filename: Artist - Title** — the media filename (without its extension) must contain artist, then the configured separator, then title.
5. Set the filename separator for the two filename modes. The default is ` - `.
6. Choose the polling interval and save.

## Windows shares and ID3 mode

When ZaraRadio runs on another Windows computer and Radio Metadata runs on Linux, share the folder containing `CurrentSong.txt` and mount it on the Radio Metadata server. Enter the Linux mount path in the input configuration.

For ID3 mode, the media-file path written inside `CurrentSong.txt` must also resolve on the Radio Metadata server. If ZaraRadio writes a Windows drive path that is not directly accessible on Linux, use filename mode or arrange a consistent path mapping before selecting ID3 mode. A shared CurrentSong file alone does not automatically make the media library accessible.

## Field mapping and limitations

| Source | Radio Metadata field |
|---|---|
| ID3 title | title |
| ID3 artist / album artist | artist |
| ID3 album | album |
| Filename parsing | title and artist |
| CurrentSong file value | retained as filename |

The connector reads the first non-empty line and enforces the 64 KiB file limit while reading (it does not load an oversized file into memory first). Filename separators must contain printable, non-whitespace characters. It does not infer a start timestamp or duration from ZaraRadio's current-song file. It also does not parse the historical activity log format in this initial implementation.

ZaraRadio's CurrentSong output can retain the last item if playback is interrupted, and certain jingles/announcements may not cause the file to change. Treat the file as ZaraRadio's current exported metadata, not as proof that audio is currently on-air.

## Scope and verification

This connector reads now-playing metadata only. It does not transfer audio, control ZaraRadio, generate RDS, or transmit RF. Automated tests cover both filename orders, Windows-style path parsing, ID3 mapping, invalid/empty files, file-size limits, and configuration validation. Live interoperability with a physical ZaraRadio 1.6.2 installation has not yet been verified.

References:
- [Media Realm: ZaraRadio now-playing TXT and log file setup](https://www.mediarealm.com.au/articles/metaradio-zararadio-now-playing-data/)
- [ZaraRadio 1.6 user manual](https://www.jefferymorseministries.com/files/radio/Zara/ZaraRadioUserManual-1.pdf)
- [Community notes on CurrentSong.txt contents](https://part15.org/community/content-media/managing-the-metadata/)
