# iAutomate Radio input connector research

## Result

**Status: blocked pending vendor instructions or a real metadata sample.** Radio Metadata does not currently claim a native iAutomate Radio connector.

## Product identity

The target is **iAutomate Radio**, the radio-automation product linked from Media Realm's January 2019 MetaRadio release note. It is not HCL iAutomate / DRYiCE iAutomate, which is an unrelated IT-operations runbook automation product.

## What is confirmed

Media Realm's January 28, 2019 MetaRadio release note says it added support for iAutomate Radio. The same note says the product was new at the time and its website contained little information. This confirms that a third-party integration existed in MetaRadio, but does not disclose how it worked.

The linked vendor domain, `iautomateradio.com`, could not be accessed during this research. Searches did not locate a vendor-published technical manual or now-playing integration specification.

## What is not established

No reliable public source located in this review establishes:

- A current-track file export format or path.
- An HTTP/API endpoint or authentication scheme.
- A TCP/UDP protocol, destination port, or message framing.
- A field schema for artist, title, album, duration, timestamp, asset type, or next track.
- The iAutomate Radio version(s) supported by the historical MetaRadio connector.

## What is needed to proceed

Please provide any iAutomate Radio manual/setup page, a screenshot of its metadata/streaming output settings, or a real now-playing file/network capture with the exact export method. With those details, Radio Metadata can implement the correct adapter and tests without guessing.

Until then, the generic file, HTTP, or TCP inputs may be used only if an iAutomate Radio installation is independently configured to produce a compatible format. That does not constitute native iAutomate Radio support.

## References

- [Media Realm: What's New in MetaRadio? January 2019](https://www.mediarealm.com.au/articles/metaradio-update-january-2019/) — identifies iAutomate Radio and confirms historical MetaRadio support, but provides no protocol details.
- [MetaRadio supported systems](https://www.mediarealm.com.au/metaradio/) — lists iAutomate among MetaRadio's input integrations.
- [MetaRadio custom inputs and outputs](https://www.mediarealm.com.au/articles/metaradio-custom-inputs-outputs/) — describes generic file/TCP/HTTP formats that could be used if iAutomate Radio can be configured to emit a compatible payload.

## Follow-up review — 2026-12-11

The [January 2019 MetaRadio release note](https://www.mediarealm.com.au/articles/metaradio-update-january-2019/) still provides the only radio-product-specific technical clue found: it announces iAutomate Radio support but explicitly says the product was new and its website contained little information. The note does not identify a file, API, transport, framing, or payload. Searches for the similarly named IT-automation products are unrelated and have been excluded.

**Decision unchanged:** need the iAutomate Radio vendor's setup instructions or an installation-generated metadata sample. No connector code can be validated from the historical compatibility announcement alone.
