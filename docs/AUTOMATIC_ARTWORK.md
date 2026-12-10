# Automatic album artwork lookup

Radio Metadata can fill a missing artwork URL using Apple iTunes Search, with Deezer as a secondary exact-match provider. This is an automatic fallback after the manually curated Artwork Library rules have been applied.

## How it works

1. Incoming metadata is checked against the Artwork Library.
2. If no artwork URL is present, and both artist and title are available, Radio Metadata searches iTunes for a song.
3. Song results are accepted only when both artist and track title match exactly after Unicode accent, punctuation, case, and whitespace normalization. A similar or ambiguous result is not used.
4. If no exact song match exists and an album name is available, the lookup makes a second album search and accepts only an exact normalized artist and album match.
5. A valid HTTPS artwork URL is added to the metadata as `art`, with its provider recorded in `artwork_source` (`iTunes Search` or `iTunes Album Search`).
6. The normal Data Rules and output-delivery pipeline then processes the enriched metadata.

Existing artwork supplied by an input or selected by a manual Artwork Library rule is never overwritten by automatic lookup.

## Cache

Results are stored in the application's SQLite database:

- Successful artwork matches are cached for 180 days.
- No-match results are cached for 24 hours.
- The cache key includes artist, title, and album so alternate album versions do not share an incorrect cached result.
- The successful provider/source label is persisted with the cached result.
- Network/API failures do not create a cache entry, allowing a later retry.

The cache is persistent across application restarts and does not require a separate database service.

## Network and privacy

The feature requires outbound HTTPS access to `itunes.apple.com`. It does not require an API key or paid subscription. Artist and track title are included in the search query sent to Apple. The lookup uses a short timeout and failures do not interrupt metadata delivery.

## Current scope

Automatic lookup checks Apple iTunes Search first, including exact album-level fallback, then Deezer for an exact normalized artist and track-title match. Provider results are cached with source attribution. The lookup does not download or host image files locally. The returned HTTPS image URL is forwarded through the existing metadata output template as `{artwork_url}`. Additional providers, configurable provider priority, configurable fallback artwork, and managed local image caching remain roadmap work.

## Manual artwork

The Artwork Library remains available for station-specific or global rules. Its manual match takes precedence over automatic lookup, and existing input artwork is preserved.


## Managed Artwork Library

The dashboard Artwork Library supports direct JPEG, PNG, GIF, and WebP uploads (8 MB maximum), external HTTP/HTTPS image URLs, station-specific or global rules, artist and album matching, exact or contains matching, priority, and a replace-existing option. Uploaded files are stored under the application's persistent data directory and served from `/artwork/{filename}`.

The library page includes text search across entry name, station, artist, and album, plus enabled/disabled filters. Duplicate match groups are identified by station, match mode, and normalized artist/album criteria; duplicate warnings are informational and do not automatically delete or merge entries.

### JSON backup and restore

- `GET /api/artwork/export` returns a versioned JSON document containing the library entries.
- `POST /api/artwork/import` accepts that document (or an object with an `entries` array), validates each row, adds up to 500 entries per request, skips IDs that already exist, and reports invalid rows without silently replacing existing records.
- `GET /api/artwork/duplicates` returns groups with identical normalized match criteria.

Exports include image URLs, not the binary image files themselves. If an entry references an image uploaded to this installation, back up the persistent artwork folder separately when moving the application to another server.
