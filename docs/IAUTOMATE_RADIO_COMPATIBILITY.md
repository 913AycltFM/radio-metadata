# iAutomate Radio compatibility research

## Current status

**Historical compatibility is documented; the native iAutomate output interface is not yet verified.** Radio Metadata must not claim a tested native iAutomate connector or invent a file path, network port, protocol, or payload.

## What is known

- Media Realm announced iAutomate Radio support in MetaRadio v1.1.7 on 28 January 2019. The announcement described iAutomate as a new radio automation product and noted that public product information was limited at the time.
- Media Realm's current MetaRadio support catalogue continues to list iAutomate.
- MetaRadio v2.6.2 release notes (27 April 2026) mention a fix for filename parsing affecting ProppFrexx and iAutomate. This indicates filename parsing is involved in at least one iAutomate-related workflow, but does not establish that file output is the only interface, identify a filename convention, or specify a folder/path or metadata layout.
- Arctic Palm's legacy capture guide lists broad input transport options (IP, serial, and file) for its own CSRDS software. It does not identify which transport iAutomate uses and is not an iAutomate setup guide.
- NRSC-G304 explains that playout-generated metadata formats are not standardized across systems. A product-specific sample is therefore required.

## What remains unverified

Public sources reviewed do not establish the exact iAutomate product/version and output module; whether the relevant output is a now-playing file, network push, serial feed, or another interface; file path, naming convention, update behavior, and encoding; network endpoint, port, framing, encoding, and authentication; field names and semantics for artist, title, duration, category/type, cart/asset ID, and event time; or how the source distinguishes the current on-air item from queued items, logs, and historical plays.

## Radio Metadata implementation boundary

The existing configurable iAutomate vendor profile may be used only when a station has an actual documented export that fits one of the profile's supported generic transports (file, documented HTTP endpoint, or TCP JSON line) and can provide the corresponding field mapping. This is generic adapter capability, not proof that iAutomate natively supports those exact transports or formats.

Do not assume a filename or folder based only on the MetaRadio release-note reference to filename parsing; reuse ProppFrexx filename rules; invent a TCP port, HTTP URL, JSON/XML schema, or serial settings; or treat a playlist/log export as live now-playing data without confirming event semantics.

## Evidence reviewed

- [MetaRadio: New in January 2019 — iAutomate Radio support](https://www.mediarealm.com.au/articles/metaradio-update-january-2019/) — announces support and notes limited public product information.
- [MetaRadio release notes](https://www.mediarealm.com.au/metaradio/downloads/) — v1.1.7 adds iAutomate support; v2.6.2 later notes a filename-parsing fix affecting iAutomate and ProppFrexx.
- [MetaRadio support catalogue](https://www.mediarealm.com.au/metaradio/support/) — lists iAutomate without a public setup procedure in the catalogue text.
- [Arctic Palm capture guide](https://arcticpalmapps.com/csl-capturing-automation-satellite-metadata/) — general CSRDS transport choices only; no iAutomate-specific protocol.
- [NRSC-G304](https://www.nrscstandards.org/standards-and-guidelines/documents/guidelines/nrsc-g304.pdf) — industry guidance that playout-generated metadata formats are not standardized.

## What would unblock native implementation

A vendor-supported iAutomate Radio setup guide or one real, current now-playing export from an installation, together with product version and transport details. For file output, a representative file and evidence of how it changes at track transitions are needed. For network/serial output, a captured sample and configured connection settings are needed. With that evidence, implement the precise parser and fixture tests.

**Status: research pending.** The configurable generic profile is not a substitute for verified native protocol support.
