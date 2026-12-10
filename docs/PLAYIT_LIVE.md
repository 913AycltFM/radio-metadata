# PlayIt Live integration

Radio Metadata reads the text-file target from PlayIt Live's built-in **Now Playing** feature. It does not use the premium PlayIt Live Control API and does not control playout or audio.

## Configure PlayIt Live

1. In PlayIt Live, open **Tools → Now Playing**.
2. Choose **Add New...** and select **Text File**.
3. Set the file path to a file on a folder that can be shared with the Radio Metadata host.
4. Set the target's template to this exact line:

```text
{{artist}}|||{{title}}|||{{genre}}|||{{duration}}|||{{type}}|||{{startedUtc}}
```

5. Save the target and start playing a track to confirm that the file updates.

The template emits artist, title, genre, full track duration (seconds), track type, and UTC start timestamp, separated by `|||`. Radio Metadata uses the first line of the file and polls it at the configured 1–300 second interval.

## Configure Radio Metadata

Add **PlayIt Live Now Playing (text file)** in Inputs:

- **File path:** absolute path as seen by the Radio Metadata host, e.g. `/mnt/playitlive/nowplaying.txt`.
- **Template field separator:** `|||` (must match the PlayIt Live template).
- **Poll interval:** 1–300 seconds.

If PlayIt Live runs on Windows and Radio Metadata runs on Linux, share the Windows folder over SMB and mount it on Linux. Enter the Linux mount path, not the Windows `C:\...` path. Ensure the service account can read the file.

## Notes and limits

- This is a read-only metadata integration. It does not transmit audio, operate the PlayIt Live playout engine, or write to RDS encoders.
- The connector consumes the documented Now Playing text-file target and the documented placeholders; it does not inspect PlayIt Live's private database.
- If the text file uses a different template, change it to the exact template above and keep the separator in both applications aligned.
- A live PlayIt Live installation has not yet been used for end-to-end interoperability testing; automated tests use representative output matching the documented template.

## Official references

- [PlayIt Live Now Playing / Metadata feature](https://www.playitsoftware.com/Features/Live/NowPlaying)
- [PlayIt Live manual — Now Playing and target configuration](https://docs.playitsoftware.com/PlayItLive/218/en-US/PlayItLive.html)
