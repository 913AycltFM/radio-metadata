# NPR Cadence output (initial integration)

Radio Metadata can append a track to the NPR Cadence episode that covers the track's start time.

> **Scope:** This is the Cadence **output** path (Add to Playlist). It is separate from the retired NPR Composer 2 input. Cadence playlist/program input is not implemented in this first pass because the current read-side playlist contract has not yet been independently verified.

## Requirements

- A Cadence Channel ID (UUID format).
- NPR-issued Cadence API Client ID and Client Secret.
- A complete station schedule in Cadence, including the episode that covers each track's start time.
- A valid IANA timezone for the channel (for example, `America/Chicago`).
- Track artist, title, start time, and duration. Radio Metadata sends duration in milliseconds as required by the observed Cadence Song payload.

The public NPR Composer retirement notice directs stations to Cadence in NPR Studio, but it does not publish the Cadence station-admin API contract. The initial request flow in this implementation follows an independently inspectable station integration and must still be verified with an NPR-issued station account before being considered vendor-certified.

## Configure

1. Open **Output Systems** and add a destination.
2. Select **NPR Cadence (Add to Playlist)**.
3. Enter the Cadence base URL (default `https://cadence.nprstations.org`), Channel ID, API Client ID, and API Client Secret.
4. Set the channel timezone. The default is `America/Chicago`.
5. Save the destination.
6. Use **Check connection** to verify that the credentials can obtain a Cadence access token. This check does not write to a playlist.

## Delivery behavior

For each metadata update, Radio Metadata:

1. Requests a bearer token using the configured client credentials.
2. Finds the Cadence episode covering the track start time.
3. Converts the start time into the configured channel timezone with its UTC offset.
4. Converts duration from seconds to milliseconds.
5. Calls the episode's `add-now` operation with title, artist, start, duration, and optional album, label, and artwork URL.

If the track has no valid duration or no matching episode exists, delivery fails clearly and no song is submitted. The **Send test** action can create a real playlist entry; use **Check connection** first, and only use Send test when you are comfortable inserting the test metadata into the active Cadence episode.

## Security and limitations

- Client Secret is stored in the application's private output configuration and is not returned by the output-list or create/update API responses.
- Editing an existing destination with a blank Client Secret keeps the saved secret.
- Requests use HTTPS and bearer authentication.
- Cadence output is append-only. Correcting a track in Radio Metadata does not automatically edit an entry already submitted to Cadence.
- The current integration sends new metadata to Cadence. It does not import Cadence playlists or program schedules as an input.
- Automated tests use mocked HTTP responses. They do not prove access to NPR's production API or validate credentials issued to a specific station.

## Protocol references

- [NPR Composer retirement notice](https://composer.nprstations.org/)
- [NPR Cadence overview and Channel ID / integration workflow](https://www.mediarealm.com.au/articles/npr-now-playing-data-connectivity/)
- [Example station implementation of Cadence station-admin API calls](https://github.com/tmoody1973/rm-playlist-v2/blob/main/packages/convex/convex/cadence.ts)
