# Radio.Cloud input connector research

## Result

**Status: blocked pending a vendor integration specification.** Radio Metadata does not currently claim a native Radio.Cloud current-on-air connector.

## What is confirmed

Media Realm lists Radio.Cloud as a supported MetaRadio input, and its support page includes a Radio.Cloud setup entry. This confirms that a third-party integration exists, but the public support material located during this review does not expose the underlying protocol or payload.

Radio.Cloud's public video material shows its dashboard displaying playout status, the current file playing, and now-playing metadata. That demonstrates that the platform has this information internally; it does not establish a supported external read API or push integration.

## What is not established

No public vendor technical reference was located that specifies:

- A public API endpoint for reading the currently playing item.
- A webhook or event subscription for current-track changes.
- An XML/JSON/text file export for third-party metadata consumers.
- A TCP/UDP/HTTP push or pull protocol and message framing.
- Authentication, station identifiers, rate limits, or a sample payload.

## Implementation decision

Do not scrape the Radio.Cloud dashboard or invent a private API endpoint. Do not treat the existence of an internal now-playing display as proof that the same data is available through a supported external interface.

## What is needed to proceed

1. Radio.Cloud's vendor-provided integration guide for external now-playing consumers; or
2. Written vendor confirmation of the supported API, webhook, file, or network interface, including authentication and an example payload; or
3. A station-generated metadata export/capture and the exact configuration used to produce it.

With that information, implement the matching adapter, tests, reconnect/poll behavior, and setup guide.

## References

- [Radio.Cloud product site](https://radio.cloud/) — vendor product entry point; no public external now-playing protocol specification was located.
- [Radio.Cloud: Monitor Your Station's Status](https://www.youtube.com/watch?v=uYLu8rgyucc) — public video shows the dashboard's playout status and current-file/now-playing views; it does not document an external API.
- [MetaRadio supported systems](https://www.mediarealm.com.au/metaradio/) — lists Radio.Cloud as an input integration.
- [MetaRadio support page](https://www.mediarealm.com.au/metaradio/support/) — lists Radio.Cloud among input-system setup assistance topics.

## Follow-up review — 2026-12-11

The [MetaRadio March 2026 update](https://www.mediarealm.com.au/articles/metaradio-update-260-march-2026/) confirms Arrakis Apex as a newly added integration and the MetaRadio catalogue lists Radio.Cloud, but neither publishes Radio.Cloud's interface. Radio.Cloud's public product information and dashboard demonstrations show internal current-file/now-playing status, not a supported external consumer endpoint. No vendor-published API reference, webhook schema, file-export setup, or TCP/UDP payload was found in this review.

**Decision unchanged:** a vendor integration guide or a station-generated export/capture is required. Dashboard scraping and guessed private endpoints remain out of scope.
