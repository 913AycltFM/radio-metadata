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
