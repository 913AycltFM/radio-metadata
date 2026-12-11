# Dalet Galaxy input connector research

## Result

**Status: blocked pending an installation-specific interface or vendor specification.** Radio Metadata does not currently claim a native Dalet Galaxy current-on-air connector.

## What the public documentation confirms

Dalet Galaxy five publishes the **WebService3 GraphQL API**. The service is deployed from Dalet Galaxy Remote Admin inventory. Its welcome page provides the GraphQL endpoint, GraphiQL browser client, and a user guide. The API supports SSL configuration and OAuth2-style login; requests use a JWT bearer token, and subscriptions send the token in the WebSocket connection initialization payload.

The published API documents:

- Asset queries and metadata retrieval.
- Configuration queries for playout stations and playout studios.
- Metadata queries and mutations.
- A GraphQL metadata subscription that notifies clients when selected metadata on selected objects changes.

These are useful integration capabilities, but they are not evidence of a live radio playout feed.

## What is not established

The public WebService3 API reference does not document:

- A query that returns the item currently on air in a radio playout station.
- A subscription or event stream for item-start/item-stop or current-playout changes.
- A stable now-playing payload containing the current title, artist, album, duration, and start time.
- A standard XML, JSON, TCP, UDP, or file-export format for current radio playout metadata.

The schema's use of the `PLAYOUT` object/station types and the existence of metadata-change subscriptions must not be mistaken for a documented current-on-air interface. A metadata notification is not necessarily a playout event.

Dalet's general API marketing describes third-party interoperability, but it does not specify a Galaxy radio now-playing operation. Dalet 5.1e's separate XML now-playing file workflow is a different product/version and is not proof of a Galaxy interface.

## What is needed to implement it safely

Any one of the following would allow further investigation:

1. The GraphiQL schema/operation documentation from the actual Galaxy installation, especially any radio playout or OnAir operations not present in the public reference.
2. Dalet's vendor-provided instructions for exporting current on-air metadata from that Galaxy version and Radio OnAir configuration.
3. A real captured current/next metadata file or message, together with the exact method used to deliver it (file path, HTTP endpoint, TCP/UDP destination, or WebSocket subscription).
4. Confirmation of the exact Dalet Galaxy product/version and whether the installation uses Dalet Radio OnAir, Galaxy five WebService3, or a separate playout/automation system.

Once supplied, the connector can be implemented with the appropriate authentication/transport, field mapping, reconnect behavior, tests, and setup guide. Until then, do not invent GraphQL fields, query names, event types, endpoint paths, or payload framing.

## References

- [Dalet Galaxy five API documentation](https://help.dalet.com/galaxy/api/latest/) — WebService3 deployment, GraphQL endpoint, authentication, documented operations, playout station/studio configuration queries, and metadata subscriptions.
- [Dalet API product page](https://www.dalet.com/tools/api/) — general third-party integration/API positioning; not a Galaxy now-playing protocol specification.
- [Dalet 5.1e now-playing XML setup](https://www.mediarealm.com.au/articles/metaradio-dalet51-now-playing/) — documents a separate 5.1e file-export workflow and should not be applied to Galaxy without confirmation.

## Follow-up review — 2026-12-11

The current [Dalet Galaxy five API reference](https://help.dalet.com/galaxy/api/latest/) remains the authoritative public technical source located. It documents WebService3 GraphQL deployment, login/JWT bearer authentication, metadata operations, and subscriptions. It does not document a radio current-on-air query or playout-change subscription. Dalet's [developer documentation landing page](https://help.dalet.com/) links to this same Galaxy five developer guide; no separate public now-playing endpoint was identified.

**Decision unchanged:** do not guess GraphQL operation names or fields. A Galaxy installation's GraphiQL schema and a real playout event sample are needed before coding a reader.

## Follow-up schema review — 2026-12-11

A fresh review of Dalet's current [Galaxy five GraphQL developer reference](https://help.dalet.com/galaxy/api/latest/) confirms the distinction between configuration, metadata, and live playout:

- The documented `stations` query can filter stations with `types: PLAYOUT`, and the `studios` query can filter studios with `types: PLAYOUT`. These queries identify playout resources; the documented outputs are station/studio configuration details, not the item currently on air.
- The schema lists `PLAYOUT` as an `ObjectType`, but the separate `ObjectTypeWithMetadata` enum used by metadata subscriptions does **not** include `PLAYOUT`. Therefore, the presence of a generic metadata subscription cannot be treated as proof that a client can subscribe to live playout state.
- The documented `assets` subscription reports asset notifications, and the `metadata` subscription reports metadata changes. Neither example establishes an item-start/current-track event or an ordered current/next playlist feed.
- WebService3 login returns a JWT bearer token, documented as valid for four hours; ordinary GraphQL requests use the `Authorization: Bearer` header, while WebSocket subscriptions pass the same authorization value in the `connection_init` payload. This is useful authentication detail if a future supported playout operation is identified, but it does not solve the missing event/query contract.

The developer-guide landing page continues to point to Galaxy five as the GraphQL API guide; no separate public current-on-air interface was identified in this review.

**Decision unchanged:** do not implement a GraphQL poller or subscription based only on the existence of playout stations, assets, or metadata notifications. A supported operation that returns the active playout item (or a documented export from the actual Galaxy/Radio OnAir installation) is still required.

Additional references:
- [Dalet Galaxy five API reference](https://help.dalet.com/galaxy/api/latest/) — current public schema, including the `PLAYOUT` distinction and JWT authentication.
- [Dalet developer documentation landing page](https://help.dalet.com/) — identifies the Galaxy five developer guide as the GraphQL API reference.


## Follow-up review — 2026-12-11 (official WebService3 guide cross-check)

The current official [Dalet Galaxy five API guide](https://help.dalet.com/galaxy/api/latest/) was opened and checked directly. It confirms the following implementation-relevant facts:

- The API is exposed by the **WebService3** application server, which is deployed from the Galaxy Remote Admin inventory. Its welcome page provides the installation's GraphQL endpoint, GraphiQL client, and user guide. The endpoint and port are installation-configured; Radio Metadata must not assume a universal URL or port.
- Login is performed with the documented GraphQL `login` mutation. The returned JWT is valid for four hours. Subsequent HTTP GraphQL requests send `Authorization: Bearer <token>`; WebSocket subscriptions send the same authorization value in the `connection_init` payload.
- The guide warns that operations run in GraphiQL act against the live Dalet site and can retrieve or update real data. Investigation should therefore use read-only operations and a suitably restricted account.
- The public guide documents the API as an interface to Dalet operations and data, but the operations reviewed still do not establish a radio current-on-air query, item-start event, or current/next metadata subscription.

### Revised integration decision

Radio Metadata's existing **Dalet Galaxy vendor profile** remains a configurable adapter for a station-provided export or a documented endpoint/feed. It is not a native WebService3 connector. A GraphQL connector should not be added merely because WebService3 exists: it needs a documented and installation-confirmed operation that returns the active playout item, plus the relevant schema and event semantics. If Dalet supplies such an operation, the implementation can then handle JWT login/refresh, read-only query or subscription, reconnects, field mapping, and tests without guessing.

### Information required from a Galaxy installation

1. Galaxy product/version and whether radio playout is handled by Galaxy Radio OnAir or another integrated system.
2. WebService3 welcome-page endpoint and the relevant GraphiQL schema/operation documentation (do not share passwords or live bearer tokens).
3. A documented read-only query/subscription or official export method for the active on-air item.
4. A sanitized sample response for a song and a non-music item, including how the event indicates that a new item has actually started.

**No native connector code was added in this pass.** The available public specification still does not define the current-on-air contract required for a reliable adapter. The generic vendor profile remains usable when the station has an actual documented file, HTTP, or TCP source.

Additional official references:
- [Dalet Galaxy five API — Getting Started](https://help.dalet.com/galaxy/api/latest/) — WebService3 deployment, installation-specific endpoint and GraphiQL entry point.
- [Dalet Galaxy five API — Authentication](https://help.dalet.com/galaxy/api/latest/) — four-hour JWT and HTTP/WebSocket authorization requirements.
- [Dalet Resource Center](https://www.dalet.com/resources/) — identifies the Galaxy five Developer Guide as the GraphQL API guide.
