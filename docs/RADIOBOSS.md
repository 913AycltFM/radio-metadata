# RadioBOSS input connector

## Status

**Implemented:** authenticated HTTP now-playing notifications from RadioBOSS into Radio Metadata. The connector accepts GET notifications and POST notifications containing JSON or URL-encoded form data. Automated tests cover token validation, metadata normalization, dispatch, and invalid/missing data. Live RadioBOSS station interoperability has not been performed.

## Recommended setup: HTTP notifications

RadioBOSS documents an HTTP notification feature for sending the current track's information to a URL. Its manual's example uses a URL such as:

```text
http://example.com/updatesonginfo.php?artist=%artist&title=%title
```

The notification variables are populated by RadioBOSS when the track starts. Radio Metadata provides an authenticated endpoint for receiving these notifications.

1. In Radio Metadata, open **Input Systems** and add **RadioBOSS**.
2. Give the input a station-specific name and station ID.
3. Save the input. Radio Metadata returns a one-time token and the receiver URL. Copy the token immediately and store it securely; the database stores only its hash.
4. In RadioBOSS, open **Settings → Options → Notifications** (the exact menu label can vary by version).
5. Enable notifications and add a **Playing track title** notification.
6. Set the URL to the receiver URL returned by Radio Metadata, append the token and the supported RadioBOSS variables as query parameters. Include at least `artist=%artist` and `title=%title`. Optional fields accepted by Radio Metadata include `album=%album`, `genre=%genre`, `showname=%showname`, `casttitle=%casttitle`, and `nextsong=%nextsong`.
7. Select UTF-8 encoding where the RadioBOSS version offers an encoding option.
8. Save the notification and start a track to test delivery. Check the input's latest metadata in Radio Metadata.

The complete URL shape is:

```text
https://YOUR-RADIO-METADATA-HOST/api/radioboss/YOUR-INPUT-ID?token=YOUR-ONE-TIME-TOKEN&artist=%artist&title=%title&album=%album&genre=%genre&showname=%showname&casttitle=%casttitle&nextsong=%nextsong
```

Replace the host, input ID, and token with the values returned by your Radio Metadata installation. Do not publish this URL: the token is a credential, and query strings may be retained in proxy or server access logs. Use HTTPS and restrict access to the receiver endpoint to trusted network paths where practical.

## Fields accepted

| RadioBOSS notification parameter | Radio Metadata field |
| --- | --- |
| `artist` / `%artist` | Artist |
| `title` / `%title` / `casttitle` / `%casttitle` | Title |
| `album` / `%album` | Album |
| `art` / `artwork_url` | Artwork URL |
| `genre` / `%genre` | Asset type / genre |
| `showname` / `%showname` | DJ / show |
| `nextsong` / `%nextsong` | Next title |
| `seconds`, `duration`, `len` | Duration in seconds or clock format |

A non-empty title is required. Unsupported or absent optional fields are left blank. The receiver rejects invalid tokens, disabled/missing inputs, malformed payloads, and payloads without a title.

## Alternative RadioBOSS interfaces

RadioBOSS also documents a `nowplaying.txt` export, optional FTP upload, and a Remote Control API. The API's `playbackinfo` action returns XML with `CurrentTrack`, `NextTrack`, playback state, and track attributes such as artist, title, album, genre, and duration. These are useful documented RadioBOSS capabilities, but the current Radio Metadata RadioBOSS connector is the authenticated notification receiver described above; it does **not** currently poll the Remote Control API or parse the nowplaying file directly.

Do not expose the RadioBOSS Remote Control API to the public internet. If a future pull-mode connector is added, it should use a trusted private network, a protected API password, bounded request timeouts, and tests against documented XML responses.

## References

- [RadioBOSS manual — Nowplaying notifications](https://www.manual.djsoft.net/radioboss/en/http_request.htm) — HTTP notifications and `%artist` / `%title` variables.
- [RadioBOSS manual — Reports](https://manual.djsoft.net/radioboss/en/log_files___reports.htm) — current-track file export, FTP upload, and HTTP current-track notifications.
- [RadioBOSS manual — Remote Control API](https://manual.djsoft.net/radioboss/en/remote_controlapi.htm) — `playbackinfo` XML response with current and next track information.
- [RadioBOSS manual — Metadata](https://www.manual.djsoft.net/radioboss/en/metadata.htm) — stream metadata configuration.
