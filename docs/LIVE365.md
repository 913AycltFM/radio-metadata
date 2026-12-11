# Live365 input connector research

## Result

**Status: blocked for inbound metadata retrieval.** Radio Metadata does not currently claim a native Live365 current-now-playing input connector.

## Direction matters

Live365's official documentation describes how broadcasters **send** metadata from their automation/encoder to Live365 so the Live365 player can display it. For example, Live365 documents Icecast title streaming and setup with automation products such as PlayIt Live.

That is an outbound path from a station's playout/encoder to Live365. It is not a documented API for Radio Metadata to read the currently playing track back from Live365.

## What is confirmed

- Live365 supports title metadata in its streaming/LiveDJ workflows.
- Its support material documents automation/encoder configuration to send title streaming.
- Live365 explains that the player can display current metadata, but the public support documentation located here does not define a supported external read endpoint.
- Live365's broadcaster feedback portal lists external API access to retrieve the current song as an idea whose status is "Under consideration". This is an indication that a public read API is not documented there; it is not a formal API deprecation or availability guarantee.

## What is not established

No vendor-published public specification was located for:

- A station-scoped HTTP/JSON/XML now-playing read endpoint.
- API authentication, rate limits, or station identifier requirements for such a read endpoint.
- A public current/last-played feed suitable for polling.
- A stable stream metadata endpoint that Radio Metadata can rely on across Live365 station/player types.

The Live365 web player may use internal service requests, but private player implementation details are not a supported public API. Radio Metadata should not scrape or depend on those undocumented calls.

## Implementation decision

Do not implement a connector by reverse-engineering the Live365 player or by treating the Live365 encoder's inbound metadata configuration as a read interface.

If the intended use is to send local automation metadata **to** Live365, use the existing station encoder/streaming workflow and the generic file/HTTP/TCP/streaming outputs where appropriate. A dedicated Live365 input requires a vendor-supported read API or a documented stream endpoint that exposes current metadata.

## What is needed to proceed

1. A Live365-published API specification for retrieving current/last-played metadata, including authentication and station identifiers; or
2. Written Live365 support confirmation of a supported public now-playing endpoint or feed, with a sample response.

## References

- [Live365: Using the Live365 Encoder](https://help.live365.com/en/support/solutions/articles/43000647601-using-the-live365-encoder) — documents sending live audio and metadata to a Live365 station.
- [Live365: Using PlayIt Live with Live365](https://help.live365.com/en/support/solutions/articles/43000533726-using-playit-live-with-live365) — documents Icecast title streaming from PlayIt Live to Live365.
- [Live365: Why is metadata delayed?](https://help.live365.com/en/support/solutions/articles/43000608525-why-is-the-metadata-delayed-and-not-displaying-in-real-time-sync-with-the-music-) — explains the Live365 player metadata/audio timing.
- [Live365 broadcaster feedback: Enable API for broadcaster external use](https://feedback.live365.com/suggestions/39219/enable-api-for-broadcaster-external-use) — request for a public current-song retrieval API, currently shown as under consideration.
- [Live365: Live365 and TuneIn On Air](https://help.live365.com/en/support/solutions/articles/43000677784-live365-and-tunein-on-air) — notes that direct metadata transmission to TuneIn is not currently supported and discusses the delayed TuneIn AIR API.
