# VirtualDJ input

Radio Metadata can read the newest entry from a VirtualDJ Track History M3U file. This is a file-based integration; it does not call VirtualDJ's private internals or identify which deck is currently audible.

## Configure VirtualDJ

1. In VirtualDJ, open Settings and search for `writeHistory`.
2. Set `writeHistory` to `Yes` so played tracks are written to History.
3. Locate the active history M3U file under VirtualDJ's Track History / History folder.
4. Make that folder available to the Radio Metadata server. If VirtualDJ runs on Windows and Radio Metadata runs on Linux, use a shared folder mounted on the Linux server.

VirtualDJ also has a `historyDelay` setting that controls how long a song must play before it is recorded in history. Therefore this integration follows the history log, not necessarily the instantaneous audible deck.

## Add the input

In **Inputs → Add metadata input**, choose **VirtualDJ Track History M3U file** and enter the absolute path to the active M3U history file as seen by the Radio Metadata server. The service account must be able to read it.

Radio Metadata reads the newest non-comment M3U entry. If the entry includes an `#EXTINF` label, it uses that label and reads the duration from the `#EXTINF` value when it is a valid non-negative number of seconds; otherwise it derives the track label from the media filename. Labels in `Artist - Title` form are split into artist and title. Other labels are treated as the title. Windows-style media paths are normalized when extracting the filename, while the original media path is retained as the playout ID.

## Limitations

- History logging is delayed by VirtualDJ's configured `historyDelay` and may not reflect the current audible deck immediately.
- The history file may contain file paths rather than complete artist/title tags. Keep your media tags or filenames in `Artist - Title` form for best results.
- This is not the VirtualDJ Network Control plugin integration. No claim is made that this provides deck-aware, sub-second updates.
- A successful file read validates the M3U parser and file permissions, not a live VirtualDJ installation.

## References

- [VirtualDJ options list](https://virtualdj.com/manuals/virtualdj/appendix/optionslist.html) — documents `writeHistory` and `historyDelay`.
- [VirtualDJ 8 User Guide](https://virtualdj.com/documents/Manuals/VirtualDJ8_User_Guide.pdf) — documents the History playlist feature.
