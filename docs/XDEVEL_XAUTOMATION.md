# Xdevel X-Automation / Xuploader input connector research

## Result

**Status: partial protocol confirmation; transport and framing still unverified.** Radio Metadata has an existing Xdevel TCP input path, but the public Xdevel documentation located here does not prove that Xautomation uses TCP for its Xuploader connection or establish the exact message framing.

## What the vendor confirms

Xdevel's Xautomation communication settings documentation states that the Xuploader entry configures the Xuploader IP address and port, and that Xautomation sends the current track metadata (Artist - Title) to Xuploader.

Xdevel's Xuploader product documentation says Xuploader can acquire data from files, HTTP commands, TCP, UDP, or an online URL, with a customizable input format. It then processes/enriches the data and distributes metadata to other destinations.

These documents confirm the intended Xautomation-to-Xuploader metadata path and that Xuploader supports several input transports. They do not identify which one is used by the Xautomation communication setting.

## What is not established

- Whether Xautomation's Xuploader connection uses TCP, UDP, or another method in the relevant version.
- Whether the connection is push or pull and which side opens the socket.
- The default port and any required Xuploader listener configuration.
- Exact payload syntax, encoding, delimiters, message terminator, and framing.
- Whether additional fields beyond Artist and Title are transmitted.

## Existing Radio Metadata behavior

Radio Metadata already has an Xdevel TCP push listener with a configurable port, artist/title separator, and newline, NUL, or connection-close framing. This is a candidate implementation based on the earlier integration assumptions; until a real Xautomation capture or vendor setup guide confirms the transport and framing, it must not be described as verified Xautomation compatibility.

## What is needed to finish verification

1. Exact Xautomation and Xuploader versions.
2. Xuploader's input configuration showing the selected transport, listen address/port, and input template.
3. One captured message sent by Xautomation when the current track changes, including the raw bytes/line ending if TCP or UDP is selected.
4. Confirmation of character encoding and whether the sender sends one datagram per track or a persistent TCP stream.

After that evidence is available, compare it with the current TCP listener and either validate it with fixtures or implement the correct transport/framing and tests. Do not assume TCP solely because Xautomation asks for an IP address and port; UDP also uses those settings.

## References

- [Xdevel Xautomation communication settings](https://helpdesk.xdevel.com/apps/xautomationxl/docs/impostazioni-comunicazione.html) — states that the Xuploader settings specify an IP address and port and send current Artist–Title metadata.
- [Xdevel metadata automation / Xuploader](https://www.xdevel.com/en/metadata-automation-en/) — lists file, HTTP, TCP, UDP, and URL as Xuploader input options, with customizable input formats.
- [MetaRadio supported systems](https://www.mediarealm.com.au/metaradio/) — lists Xdevel X-Automation as a supported input; does not publish the protocol details.
