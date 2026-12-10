# Automatic album artwork lookup

Radio Metadata can fill a missing artwork URL using the public Apple iTunes Search API. This is an automatic fallback after the manually curated Artwork Library rules have been applied.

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

Apple iTunes Search is currently the automatic artwork provider. It supports strict normalized song matching followed by an exact album-level fallback; it is not yet a multi-provider artwork engine and does not download or host image files locally. The returned HTTPS image URL is forwarded through the existing metadata output template as `{artwork_url}`. Additional providers, configurable provider priority, configurable fallback artwork, and managed local image caching remain roadmap work.

## Manual artwork

The Artwork Library remains available for station-specific or global rules. Its manual match takes precedence over automatic lookup, and existing input artwork is preserved.
