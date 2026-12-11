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


## Additional public-source review — 2026-12-11

A fresh search of Radio.Cloud's public material found a vendor-published station-monitoring video dated January 23, 2023. It explicitly demonstrates the Radio.Cloud dashboard's playout status, current-file view, and now-playing metadata. The video description directs integration questions to **us@radio.cloud**. This is useful confirmation that Radio.Cloud exposes the information to its own dashboard and provides a vendor contact, but it still does not document a supported external consumer interface.

The current public product information located for the separate similarly named RadioCloud.app describes a streaming/monetization platform and does not establish that it is the Radio.Cloud automation product listed by MetaRadio. Do not conflate similarly named services or use their endpoints as a Radio.Cloud connector.

### Implementation decision

No native Radio.Cloud parser, API poller, or listener is added in this review. The existing configurable vendor-profile option remains available, but it can only be used when a station/vendor supplies a documented file, endpoint, or TCP feed and its real field mapping. Dashboard scraping, guessed API routes, and guessed credentials remain out of scope.

### Vendor information request

The specific information needed from Radio.Cloud is:

1. Whether third-party applications may read current now-playing metadata.
2. The supported method: REST/HTTP API, webhook, file export, TCP/UDP, or another documented interface.
3. Authentication method and station identifier requirements.
4. A redacted example response/message and the meaning of its fields.
5. Rate limits, update frequency, and whether the data represents the currently playing item or a schedule/playlist item.

The vendor's public video description lists **us@radio.cloud** for further information. A concise request can ask for the current now-playing integration guide and a sample payload. No Radio.Cloud account, station access, or user-owned sample is assumed.

References:
- [Radio.Cloud — Monitor Your Station's Status](https://www.youtube.com/watch?v=uYLu8rgyucc) — vendor-published video; demonstrates dashboard playout status, current file, and now-playing metadata; description lists us@radio.cloud.
- [Radio.Cloud product site](https://radio.cloud/) — vendor product entry point; no public external now-playing protocol specification located.
- [MetaRadio supported systems](https://www.mediarealm.com.au/metaradio/) — lists Radio.Cloud as an input integration.
- [MetaRadio support page](https://www.mediarealm.com.au/metaradio/support/) — lists Radio.Cloud among input-system setup assistance topics.
