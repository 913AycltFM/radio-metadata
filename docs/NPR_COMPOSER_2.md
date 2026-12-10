# NPR Composer 2 (legacy) input

> **Legacy service notice:** NPR Composer 2 has been retired and replaced by NPR Cadence. This connector targets the legacy Composer widget API only. It works only while the specific station's existing Composer widget endpoint remains reachable. It is not a Cadence connector.

## What it does

Radio Metadata polls the public NPR Composer 2 widget endpoint for the current item and program information:

`https://api.composer.nprstations.org/v1/widget/{UCS}/now?format=json&style=v2&show_song=true`

The connector reads:

- Track title, artist / performer, album or collection, and artwork URL
- Track duration (Composer's millisecond duration is normalized to seconds)
- Current program name, format, and program ID
- Program host / presenter when included by the widget

If the widget has a current program but no current song, the program name is used as the current item with asset type `Program`.

## Find the UCS / widget ID

Use the station's existing NPR Composer-powered playlist page. In the browser's developer tools, inspect the page's network requests and find a request to:

`api.composer.nprstations.org/v1/widget/{UCS}/now`

The 24-character hexadecimal value between `/widget/` and `/now` is the UCS / widget ID. The legacy API examples include the public widget endpoints documented by station playlist pages and integrations. Do not substitute a Cadence Channel ID; they are different identifiers.

## Configure Radio Metadata

1. Open **Input Systems** and add an input.
2. Select **NPR Composer 2 (legacy API · polling)**.
3. Enter a descriptive input name.
4. Enter the 24-character UCS / widget ID.
5. Enter the destination station ID used by Radio Metadata outputs, such as `main_fm`.
6. Choose a poll interval from 1 to 300 seconds.
7. Use **Test connection** before saving. The test does not add a song-history record.
8. Save the input.

The API is public and this legacy connector does not require NPR API credentials. If the test fails because the legacy API or widget has been retired or disabled, the station must obtain access to the replacement NPR Cadence service; this connector cannot convert a Composer UCS into Cadence credentials or a Cadence channel ID.

## Compatibility limits

- This is a read-only polling input. It does not edit NPR playlists or submit tracks to Composer / Cadence.
- The Composer API may be withdrawn at any time because Composer 2 is retired.
- The station's widget must expose the current `onNow` song/program response.
- Radio Metadata's automated tests validate supported response shapes, field mapping, error handling, and configuration. They do not establish live NPR vendor interoperability.
- NPR Cadence support is a separate future integration and must use its current supported authentication and API.

## References

- [NPR Composer service notice](https://composer.nprstations.org/)
- [Legacy Composer widget API examples](https://api.composer.nprstations.org/)
- [Composer / Cadence migration and integration overview](https://www.mediarealm.com.au/articles/npr-now-playing-data-connectivity/)
