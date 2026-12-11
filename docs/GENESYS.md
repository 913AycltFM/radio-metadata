# Genesys radio automation compatibility research

## Current status

**Research pending — no native Genesys connector is claimed.**

Genesys appears in the MetaRadio supported-input catalogue and in an older Arctic Palm CSRDS automation-source list. Those references establish that a Genesys-branded radio automation integration has existed, but they do not describe how a third-party application receives now-playing data.

## What is known

- MetaRadio lists **Genesys** among supported radio automation inputs.
- Arctic Palm's legacy CSRDS material also lists Genesys as an automation source. Its documentation explains that CSRDS can accept different automation-specific formats, but does not publish a Genesys-specific transport or record schema.
- A Nautel/CSRDS configuration example includes a selectable Genesys format. It does not provide the corresponding packet layout, XML structure, or setup instructions.
- Searches for current public Genesys documentation predominantly return Genesys contact-center products. Their interaction, recording, and call-flow APIs are unrelated to radio playout metadata and must not be reused as a presumed Genesys radio connector.

## Why implementation is deferred

There is not enough public evidence to safely implement a native input. In particular, the project has not verified:

- The exact radio automation product/vendor and software generation referred to by the name Genesys.
- Whether it exports metadata through a file, TCP, UDP, serial, HTTP, or another transport.
- Message framing, encoding, and maximum record size.
- The actual field names and meaning for artist, title, duration, category, cart/asset ID, and play time.
- Required setup steps and whether the output is a current-track event or a history/log record.

Implementing a guessed XML parser or TCP listener would risk advertising a connector that cannot receive real Genesys output.

## Evidence reviewed

- [MetaRadio supported input catalogue](https://www.mediarealm.com.au/metaradio/support/) — lists Genesys, without a public Genesys-specific setup specification.
- [Arctic Palm: Capturing Automation/Satellite Metadata](https://arcticpalmapps.com/csl-capturing-automation-satellite-metadata/) — legacy CSRDS supported-systems list includes Genesys; does not publish its protocol or payload.
- [Nautel/CSRDS configuration example](https://support.nautel.com/content/user_files/sites/2/2018/07/Tips-N-Tricks-Jeff-Welton-NUG2018.pdf#page=23) — shows a Genesys format option in CSRDS, but not its wire/file format.

## What would unblock implementation

A vendor-provided setup guide or a real sample/export from the relevant Genesys radio automation installation, together with the transport details and software version. Once available, implement the documented interface and add representative parser, configuration, and end-to-end dispatch tests.

Until then, Genesys remains a research-pending compatibility target, not an implemented connector.

## Follow-up review — 2026-12-11

A fresh search again found the radio-specific evidence limited to historical CSRDS compatibility. Arctic Palm's legacy [supported automation list](https://arcticpalmapps.com/csl-capturing-automation-satellite-metadata/) includes Genesys, and a [Nautel/CSRDS configuration example](https://support.nautel.com/content/user_files/sites/2/2018/07/Tips-N-Tricks-Jeff-Welton-NUG2018.pdf#page=23) shows a selectable Genesys input format. Neither publishes the corresponding bytes, framing, field layout, or vendor setup instructions. Current Genesys documentation search results continue to point to unrelated contact-center software, which is not a valid substitute.

**Decision unchanged:** the exact radio product/version and one real Genesys export or packet capture are required. No safe native parser can be written from the format label alone.


## Product identification follow-up — 2026-12-11

The likely radio product is **Genesys radio playout/automation associated with Broadcast Bionics**, rather than Genesys contact-centre software. Broadcast Bionics is identified as a distributor of the Genesys playout system, and Empirical describes stations using Genesys Radio Automation.

Additional references clarify one possible metadata mechanism but do not yet establish a live input:

- A third-party playout/tagging reference documents Genesys use of CartChunk metadata and a direct "Send to" workflow. The described direction is **asset import into Genesys**: WAV files containing embedded CartChunk data are placed in a monitored import folder for the Genesys Engine. This is not proof of an outbound live now-playing feed.
- CartChunk is a shared embedded audio-file metadata format used by multiple playout products. Reading tags from a library WAV file cannot by itself establish which item is currently on air.
- Futuri's automation integration overview lists Genesys as compatible with Futuri Mobile, but directs customers to coordinate integration setup with Futuri support; it does not publish the Genesys metadata packet specification.

The public references located still do not establish a supported Genesys-to-third-party current-track interface, including a live export path, network endpoint, message framing, or event schema. Do not implement a listener based only on CartChunk WAV tags or invent a port, packet format, or API.

Useful references:
- [Futuri automation integration overview](https://futurimedia.freshdesk.com/support/solutions/articles/44002565380-automation-system-integration-overview-for-futuri-mobile) — lists Genesys as compatible and says setup is coordinated with Futuri support.
- [Broadcast Bionics Genesys distributor reference](https://www.pauldenton.co.uk/DM.htm) — identifies Broadcast Bionics as a distributor of the Genesys playout system.
- [Genesys radio automation reference](https://empirical.co.za/) — Empirical identifies Genesys Radio Automation in its radio-broadcast product/customer context.
- [Genesys CartChunk and Send-to workflow](https://www.charliedavy.co.uk/help/MyLibrary/scr/Genesys.htm) — describes WAV asset import into a monitored Genesys folder, not live now-playing export.
- [CartChunk format overview](https://www.charliedavy.co.uk/help/MyLibrary/scr/Tag_Types.htm) — identifies CartChunk as a metadata format used by several playout systems.

**Decision unchanged:** native connector implementation remains blocked pending Genesys-specific outbound now-playing documentation or a real station capture.


## Connector implementation review — 2026-12-11

The current MetaRadio support catalogue continues to list Genesys as a supported input, but its public support page does not provide a Genesys setup procedure, transport selection, or sample payload. This confirms the compatibility target, not an implementable protocol.

A review of the legacy Arctic Palm capture guide adds only generic transport context: its system can capture metadata over IP, serial, or from a file, and its compatibility table includes Genesys. It does not identify which of those transports Genesys uses or describe a Genesys-specific record. The generic choices must not be converted into assumed Genesys settings.

Genesys Cloud Audio Connector documentation was also checked and explicitly describes bidirectional voice-interaction streaming for contact-center voice bots. It is unrelated to the Genesys radio playout product and is not a valid input protocol for Radio Metadata.

**Implementation decision:** the existing configurable Genesys vendor profile remains the safe supported path for a station that already has a documented file, HTTP, or TCP export. No separate native listener or parser is being added until the actual Genesys radio automation version and its outbound now-playing format are known. This avoids presenting a made-up connector as working support.

Additional evidence reviewed:
- [MetaRadio support catalogue](https://www.mediarealm.com.au/metaradio/support/) — Genesys appears in the supported list, without a public Genesys-specific setup guide.
- [Arctic Palm capture guide](https://arcticpalmapps.com/csl-capturing-automation-satellite-metadata/) — explains generic IP, serial, and file capture; its Genesys entry has no protocol or payload definition.
- [Genesys Cloud Audio Connector](https://help.genesys.cloud/articles/audio-connector-overview/) — contact-center voice-bot audio integration, not radio playout metadata.

**Next implementation requirement:** obtain the Genesys radio automation product/version and one sample of its actual live output (file contents or captured network/serial message), plus the configured transport details. With that evidence, the native connector can be implemented and fixture-tested against real data.


## Protocol boundary review — 2026-12-11

The additional standards and capture references reinforce why a generic transport cannot be treated as a Genesys protocol:

- The NRSC-G304 guidance explains that playout systems do not share a standardized generated-metadata format. Some use proprietary formats and some only write a now-playing file. This is industry context, not a Genesys specification.
- Arctic Palm's capture guide describes IP, serial, and file as general ways its CSRDS product can receive automation metadata. It explicitly separates the communication method from the selected system-specific format and filtering rules. Its Genesys entry does not identify which method or record layout applies.
- Arctic Palm's CSRDS overview likewise lists Genesys as a supported source but does not publish a Genesys-specific setup or payload. The page also states that Arctic Palm support ended in 2022, so it should be treated as historical compatibility evidence, not current vendor setup guidance.
- MetaRadio's current public catalogue still lists Genesys, but does not expose a public Genesys setup guide or payload specification.

**Implementation boundary:** Radio Metadata may accept a Genesys feed through the existing configurable vendor profile only when a station has a documented, working file, HTTP, or TCP export and supplies the actual field mapping. The profile's generic transport support is not evidence that Genesys itself natively provides any of those transports. Do not add default ports, guessed endpoints, guessed XML/JSON paths, or a Genesys-specific listener.

References reviewed:
- [NRSC-G304: Guidelines for the Implementation of the NRSC-5 Digital Radio Broadcasting Standard](https://www.nrscstandards.org/standards-and-guidelines/documents/guidelines/nrsc-g304.pdf) — explains that playout-generated metadata formats are not standardized and may be proprietary.
- [Arctic Palm: CSRDS](https://arcticpalmapps.com/csrds/) — historical supported-system listing and general capture/output capabilities; no Genesys-specific wire format.
- [Arctic Palm: Capturing Automation/Satellite Metadata](https://arcticpalmapps.com/csl-capturing-automation-satellite-metadata/) — distinguishes transport, format, and event filtering; no Genesys-specific transport selection.
- [MetaRadio supported input catalogue](https://www.mediarealm.com.au/metaradio/) — lists Genesys without a public protocol specification.

**Status remains research pending.** A vendor-supported outbound now-playing setup guide or a real station export/capture with product version and transport details is still required before implementing a native Genesys parser.


## Futuri integration evidence review — 2026-12-11

Futuri's current automation integration overview (modified December 18, 2025) explicitly lists Genesys among the automation systems compatible with Futuri Mobile. The same article says initial setup is coordinated with Futuri VIP Support and provides detailed setup articles for several other systems, but not Genesys. This confirms a real integration relationship in the Futuri ecosystem; it does **not** disclose a reusable Genesys-to-third-party metadata protocol, endpoint, export file, or payload.

Broadcast Bionics product material also describes metadata acceptance by its Z/IPStream encoders from popular playout systems and mentions RS-232/USB-to-RS-232 metadata input. Those are capabilities of the encoder product, not evidence that Genesys uses that transport or a documented Genesys packet format. They must not be turned into assumed Genesys defaults.

Evidence:
- [Futuri — Automation System Integration Overview for Futuri Mobile](https://futurimedia.freshdesk.com/support/solutions/articles/44002565380-automation-system-integration-overview-for-futuri-mobile) — lists Genesys as compatible and says integration setup is coordinated with Futuri VIP Support; no Genesys setup procedure or payload is published.
- [Broadcast Bionics — Z/IPStream R1](https://bionic.radio/ProductDetail.cshtml?ProductId=186) — describes general metadata support for popular playout platforms and RS-232 input, without identifying a Genesys-specific format.
- [Broadcast Bionics — Z/IPStream R/2](https://www.bionics.co.uk/ProductDetail.cshtml?ProductId=28) — describes flexible metadata input from multiple playout systems, without publishing a Genesys-specific protocol.
- [Arctic Palm — Capturing Automation/Satellite Metadata](https://arcticpalmapps.com/csl-capturing-automation-satellite-metadata/) — historical CSRDS compatibility listing includes Genesys, but Arctic Palm support ended in 2022 and the page does not specify Genesys transport or record layout.

**Decision:** no native Genesys parser or listener is added in this pass. The Genesys option remains available in Input Systems through the configurable vendor profile, for a station that can supply its own documented JSON/XML file, HTTP/HTTPS endpoint, or newline-delimited TCP JSON feed. This is not a claim that Genesys itself natively emits any one of those formats.

**To move from profile to native connector:** obtain the exact Genesys product/version and a vendor- or station-confirmed outbound now-playing configuration, including transport, message framing, and one sanitized real event. If the station's only integration is via Futuri Echo or another middleware, document and configure that middleware's actual export instead of attributing it to a Genesys-native interface.
