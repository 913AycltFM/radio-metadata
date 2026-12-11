# BreakawayCD input connector research

## Result

**Status: transport confirmed; exact protocol details pending.** Radio Metadata does not yet claim a native BreakawayCD connector.

## What the official product page confirms

The official BreakawayCD product page states that:

- Now-playing metadata is available as an MQTT data topic.
- HTTP GET can be used in the Now Playing output.
- BreakawayCD includes an MQTT server for external integration.
- BreakawayCD is a three-deck CD player intended for broadcast use, and its metadata is sourced from online CD databases.
- The product can also write files to a directory for automation-system ingestion.

This is enough to confirm that there are intended external metadata integration paths. It is not enough to implement a reliable protocol adapter.

## Missing protocol details

The public product page and linked public API reference do not specify:

- Exact MQTT broker host/port defaults and whether TLS is supported.
- MQTT topic name(s), wildcard behavior, QoS, retain behavior, and client authentication.
- Exact JSON or text payload schema and field names.
- How deck identity and active/on-air deck are represented.
- Whether events distinguish current, next, stopped, paused, and track-ended states.
- Exact HTTP GET request template, URL parameter names, or request authentication.
- Whether the HTTP GET path sends data to a configured endpoint or exposes a local endpoint to poll.

The public GitHub API link on the product page points to a repository containing CD ripping/cataloging examples; it does not publish the missing now-playing MQTT topic/payload contract.

## Implementation decision

Do not guess MQTT topics, JSON keys, HTTP query parameters, or deck-selection behavior. A generic MQTT subscriber or HTTP receiver can be reused once the actual message contract is known, but it must not be labeled as BreakawayCD-native until the correct payload and active-deck semantics are verified.

## What is needed to proceed

Please obtain one of the following from a BreakawayCD installation or its vendor documentation:

1. A sample MQTT message including the topic and payload, captured while a track starts and changes.
2. The BreakawayCD MQTT configuration screen/export showing broker settings, topics, and authentication.
3. The Now Playing HTTP GET configuration and one example of the exact URL/request generated.
4. Vendor confirmation of how the on-air/active deck is identified when more than one deck is loaded.

With that information, implement the adapter, validation, tests, reconnection behavior, and setup guide. Until then, the generic MQTT/HTTP connectors remain the supported route where users can configure the documented details themselves.

## References

- [BreakawayCD official product page](https://www.breakawaysoftware.com/breakawaycd) — confirms MQTT now-playing topic, HTTP GET now-playing output, built-in MQTT server, and file output for automation ingestion.
- [BreakawayCD 3-Deck product listing](https://www.breakawaysoftware.com/store/p/breakawaycd-3-deck-professional-cd-player-r7fbx) — repeats the MQTT and custom API integration capabilities.
- [MetaRadio March 2026 update](https://www.mediarealm.com.au/articles/metaradio-update-260-march-2026/) — confirms BreakawayCD was added as a supported input by another product, without publishing its protocol.
