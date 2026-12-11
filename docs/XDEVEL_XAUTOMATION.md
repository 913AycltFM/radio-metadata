# Xdevel X-Automation

## Research status

**In development — waiting for a representative Xuploader TCP capture or vendor protocol specification.** This is not yet counted as an implemented input connector.

Xdevel's official Xautomation documentation confirms an integration point for Xuploader:

- Open Xautomation's communication settings.
- The **Xuploader** setting contains the IP address and TCP port used to communicate with Xuploader.
- Xdevel states that this connection sends the currently playing item's metadata as **Artist - Title**.

Xdevel's Xuploader product description separately says it can acquire metadata from files, HTTP commands, TCP, UDP, or an online URL, with a customizable input format. These facts establish the intended product-to-product workflow, but they do not publish the actual Xautomation-to-Xuploader TCP wire format.

## What is confirmed

- Direction: Xautomation sends metadata to the configured Xuploader IP address and port.
- Transport: the integration is configured as an IP address and port; Xdevel describes Xuploader TCP acquisition as supported.
- Documented content: artist and title, presented as `Artist - Title`.

## What is not yet documented

The public Xdevel material located for this review does not specify:

- Whether the TCP payload is newline-delimited, null-terminated, length-prefixed, or kept open as a persistent connection.
- Character encoding, line endings, or any additional framing bytes.
- Whether artist and title are always separated by the literal ` - ` sequence.
- Whether album, duration, cart, category, or upcoming-track fields are sent.
- Whether the same protocol applies across Xautomation editions and versions.

Radio Metadata will not assume these details or label a guessed parser as Xdevel-compatible.

## Information needed to finish the connector

Please provide one of the following from an Xautomation installation:

1. A raw TCP capture of the bytes Xautomation sends to Xuploader when a track starts (best option; include at least two consecutive track changes), or
2. A vendor-provided Xuploader/Xautomation interface specification describing TCP framing and payload format.

A capture should be saved as raw bytes or exported from Wireshark as packet bytes; do not retype or reformat the payload. Remove any private station information before sharing.

Once the actual payload is available, Radio Metadata can implement and test the correct TCP receiver, field parser, reconnect behavior, and dashboard configuration. Until then, the existing Generic TCP input remains available for documented newline-delimited JSON, but it is not a substitute for verified Xdevel protocol support.

## References

- [Xdevel — Xautomation communication settings](https://helpdesk.xdevel.com/apps/xautomationxl/docs/impostazioni-comunicazione.html) — documents the Xuploader IP/port setting and Artist - Title metadata transfer.
- [Xdevel — Metadata automation / Xuploader](https://www.xdevel.com/en/metadata-automation-en/) — describes Xuploader's supported acquisition sources and customizable input format.
- [MetaRadio support list](https://www.mediarealm.com.au/metaradio/support/) — lists Xdevel X-Automation as a supported input in MetaRadio; it does not disclose the underlying wire protocol.
