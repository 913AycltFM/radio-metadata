# OtsAV Radio input

Radio Metadata can read the latest played-to-air item from an OtsAV **Play Log** in CSV or TXT format.

OtsAV's published documentation confirms that it writes a daily play log and supports a simple TXT format and a CSV format with additional reporting information. The published documentation does not specify a universal CSV column order or TXT line grammar. Radio Metadata therefore lets you map CSV columns and define a regular expression for TXT lines instead of guessing at undocumented layouts.

## 1. Enable OtsAV logging

In OtsAV:

1. Open **Options → Logging**.
2. Enable logging.
3. Choose the Play Log format: TXT or CSV.
4. Confirm the log directory.

OtsAV's documented default log directory is `C:\\OtsLabs\\Logs`. The log filename is based on the local date, in the form:

- `YYYY-MM-DD-playlog.txt`
- `YYYY-MM-DD-playlog.csv`

OtsAV also supports changing the log directory with the `/LOGPATH="..."` startup option. The play log records items that actually went to air, not items that were only cued. Logging can be disabled, and the OtsAV option **Do Not Update Item Last Play Info** suppresses play-log updates.

If you run multiple OtsAV instances, configure a separate log directory for each instance.

## 2. Make the log readable to Radio Metadata

Radio Metadata must be able to read the log file on the machine where the Radio Metadata service runs.

- If both applications run on Windows, grant the service account read access to the OtsAV log directory.
- If OtsAV runs on another Windows machine and Radio Metadata runs on Linux, share the directory over SMB and mount it on the Radio Metadata host. Enter the mounted Linux path, for example `/mnt/otsav/Logs`.
- Do not enter a Windows `C:\\...` path on a Linux host unless that path is actually mounted and accessible there.

## 3. Configure the connector

1. In Radio Metadata, open **Input Systems** and add an input.
2. Select **OtsAV Radio Play Log (CSV / TXT file)**.
3. Enter a name and the absolute path to either the OtsAV Logs directory or one specific play-log file.
4. Choose **Auto**, **CSV**, or **TXT**.
   - **Auto** checks today's `YYYY-MM-DD-playlog.csv` first, then today's TXT file, when a directory is selected.
   - When you provide a specific file, select its matching format or leave Auto to infer it from the extension.
5. Set the timestamp timezone to the timezone used by the OtsAV computer. This is used only for timestamps that do not include their own timezone.
6. Choose a polling interval. One to five seconds is a practical starting point for a live station, subject to the load of your system and shared storage.
7. Select **Test connection** and save after the latest item is read successfully.

## 4. CSV configuration

The CSV format is the recommended choice when available because it can contain additional reporting fields.

- Enable **CSV has a header row** if the first row contains column names.
- Choose the delimiter used by your file: comma, semicolon, tab, or pipe.
- Configure the JSON mapping from Radio Metadata fields to CSV header names. For example, if your file has columns named `Artist`, `Title`, `Album`, and `Duration`, use:

```json
{
  "artist": "Artist",
  "title": "Title",
  "album": "Album",
  "duration": "Duration",
  "timestamp": "Start Time"
}
```

Header matching is case-insensitive. The required fields are `artist` and `title`. Optional mappings include `album`, `duration`, `timestamp`, `art`, and `asset_type`.

If your CSV has no header row, disable the header option and map fields to **zero-based column numbers** instead. For example, `"artist": "1"` means the second column. Confirm the positions against your actual OtsAV CSV file; Radio Metadata does not assume a vendor column order.

## 5. TXT configuration

The public OtsAV documentation identifies the TXT play-log format but does not publish its exact line layout. For that reason, TXT mode requires a regular expression that matches your actual log lines.

The expression must define named capture groups for `artist` and `title`. Optional named groups are `album`, `duration`, `timestamp`, `art`, and `asset_type`.

For example, **only if** your actual text lines use the pattern `timestamp | artist | title`, this expression would match them:

```regex
(?P<timestamp>[^|]+)\|\s*(?P<artist>[^|]+)\|\s*(?P<title>.+)
```

This is an example pattern, not a claim about OtsAV's default TXT layout. Inspect your own play-log file and adapt the expression to its real contents.

## 6. How it works

- The connector reads the most recent portion of the current daily play log; it does not upload or modify the OtsAV file.
- It selects the newest non-empty CSV record or the newest TXT line matching your configured pattern.
- It maps artist, title, album, duration, artwork, asset type, and play timestamp where available.
- It reads at most the last 256 KiB of the log on each poll to keep file access bounded.
- The latest item flows into the normal Radio Metadata history, merge, rules, and output pipeline.

The log is append-only and rotates daily. If the file is missing, empty, inaccessible, or its latest record cannot be parsed, the connector reports an input error instead of inventing track metadata.

## Limitations and verification

- Automated tests use representative CSV/TXT fixtures. They do not establish the exact layout of every OtsAV release or station configuration.
- Live OtsAV interoperability has not yet been verified against a running OtsAV installation.
- The connector reads the OtsAV Play Log; it does not control OtsAV playback or alter its scheduling.
- OtsAV play logging is a feature of OtsAV. Radio Metadata does not add OtsAV licensing, trials, or activation checks.
- Metadata distribution does not transmit RF or audio.

## Official references

- [OtsAV Scheduling & Logging documentation](https://otslabs.ots7.com/omql-docs-osh/) — daily play-log files, TXT/CSV options, log location, and logging behavior.
- [OtsAV release notes](https://otsav.ots7.com/download-relnotes/) — OtsAV API information, which is separate from this file-based connector.
- [MetaRadio 2.1 release notes](https://www.mediarealm.com.au/articles/metaradio-update-210-february-2024/) — confirms OtsAV CSV and TXT input support in MetaRadio.
