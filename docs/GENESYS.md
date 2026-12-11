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
