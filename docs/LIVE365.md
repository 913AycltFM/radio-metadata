# Live365 input connector research

## Result

**Status: blocked for inbound metadata retrieval.** Radio Metadata does not currently claim a native Live365 current-now-playing input connector.

**Reviewed: 2026-12-11.**

## Direction matters

Live365's official documentation describes how broadcasters **send** metadata from their automation/encoder to Live365 so the Live365 player can display it. The Live365 Encoder can ingest metadata from an automation system through either a configured text file or a TCP connection. This is an input to the Live365 Encoder, not a read interface exposed by Live365 for Radio Metadata.

Live365's own instructions for PlayIt Live likewise describe sending title metadata over an Icecast2 LiveDJ connection. That is an outbound path from station playout/automation to Live365. It does not establish a supported API for Radio Metadata to read the currently playing track back from Live365.

## What is confirmed

- Live365 supports title metadata in its streaming/LiveDJ workflows.
- The Live365 Encoder can receive metadata from an automation system using a text file or TCP connection.
- Live365 uses a proprietary streaming server based on Icecast2 and delivers streams in ICY and HLS formats.
- Live365's support material documents automation/encoder configuration to send title streaming.
- Live365's broadcaster feedback portal lists external API access to retrieve the current song as an idea whose status is "Under consideration" when reviewed. This is an indication that a public read API is not documented there; it is not a formal API deprecation or availability guarantee.

## What is not established

No vendor-published public specification was located for:

- A station-scoped HTTP/JSON/XML now-playing read endpoint.
- API authentication, rate limits, or station identifier requirements for such a read endpoint.
- A public current/last-played feed suitable for polling.
- A stable stream metadata endpoint that Radio Metadata can rely on across Live365 station/player types.
- A documented HLS metadata format or a guaranteed ICY metadata interface suitable for a supported Radio Metadata connector.

The fact that Live365 delivers ICY and HLS streams does not by itself define a stable metadata retrieval API or guarantee that every station's current track metadata is available to an external polling client. The Live365 web player may use internal service requests, but private player implementation details are not a supported public API. Radio Metadata should not scrape or depend on those undocumented calls.

## Implementation decision

Do not implement a connector by reverse-engineering the Live365 player or by treating the Live365 Encoder's inbound metadata configuration as a read interface.

If the intended use is to send local automation metadata **to** Live365, configure the Live365 Encoder's documented text-file or TCP metadata capture path and use the appropriate existing Radio Metadata output/transport where its format matches the encoder's configured input. This is an encoder-ingestion workflow, not a Live365 input connector.

A dedicated Live365 input requires a vendor-supported read API or a documented stream metadata interface with a stable format and retrieval method. Do not claim that the generic Icecast input is a verified Live365 reader without a supported status/metadata endpoint and a real station test.

## What is needed to proceed

1. A Live365-published API specification for retrieving current/last-played metadata, including authentication and station identifiers; or
2. Written Live365 support confirmation of a supported public now-playing endpoint or feed, with a sample response; or
3. A vendor-documented stream metadata retrieval method, including format, endpoint/headers, station identification, and polling/connection behavior, followed by a real Live365 station test.

## References

- [Live365: Using the Live365 Encoder](https://help.live365.com/en/support/solutions/articles/43000647601-using-the-live365-encoder) — documents sending live audio and metadata to a Live365 station; metadata can be ingested by the encoder from a text file or TCP connection.
- [Live365: What server types does Live365 use?](https://help.live365.com/en/support/solutions/articles/43000532835-what-server-types-does-live365-use-) — identifies Live365's proprietary Icecast2-based streaming service and ICY/HLS delivery.
- [Live365: LiveDJ Streaming](https://help.live365.com/en/support/solutions/articles/43000533541-how-do-i-find-my-live-stream-credentials-) — documents LiveDJ connection credentials and Icecast protocol requirements.
- [Live365: Using PlayIt Live with Live365](https://www.playitsoftware.com/FAQs/q/how-do-i-connect-playit-live-to-live365) — documents Icecast title streaming from PlayIt Live to Live365.
- [Live365 broadcaster feedback: Enable API for broadcaster external use](https://feedback.live365.com/suggestions/39219/enable-api-for-broadcaster-external-use) — request for a public current-song retrieval API, shown as under consideration when reviewed.

## Follow-up review — 2026-12-11

Live365's current [Encoder setup article](https://help.live365.com/en/support/solutions/articles/43000647601-using-the-live365-encoder) describes the desktop encoder as sending audio and metadata to a Live365 station and documents its stream configuration. This confirms the direction of the supported workflow: metadata is supplied to Live365. It does not document a station-scoped API for retrieving current track data back out. Live365's public broadcaster help/FAQ also does not provide a current-track API specification.

**Decision unchanged:** no private player endpoint scraping. A Live365-published read API or documented stable stream metadata retrieval method is required for a supported inbound connector. Existing file/TCP pathways can be used to feed the Live365 Encoder in the opposite direction where the formats match.
