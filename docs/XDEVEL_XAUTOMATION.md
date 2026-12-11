# Xdevel X-Automation / Xuploader input connector

## Status

**Configurable TCP and UDP text listeners implemented.** Radio Metadata can receive Artist–Title text over either TCP or UDP, with a configurable separator. TCP supports newline, NUL-byte, or connection-close framing; UDP treats each datagram as one metadata record.

## What the vendor confirms

Xdevel's Xautomation communication settings documentation states that the Xuploader entry configures the Xuploader IP address and port, and that Xautomation sends the current track metadata (Artist - Title) to Xuploader.

Xdevel's Xuploader product documentation says Xuploader can acquire data from files, HTTP commands, TCP, UDP, or an online URL, with a customizable input format. The documentation does not identify which transport is used by the Xautomation communication setting or publish a universal raw payload/framing specification.

## Configure Radio Metadata

1. In **Input Systems**, add **Xdevel X-Automation (Xuploader TCP/UDP text)**.
2. Enter a station ID and listener port. The default port is **3603**; this is a Radio Metadata default, not a vendor-mandated port.
3. Select **TCP** or **UDP** to match the transport selected in your Xuploader configuration.
4. Set the Artist / Title separator. The default is ` - `, matching Xdevel's published Artist–Title description.
5. For TCP, select the record boundary that matches the sender: newline, NUL byte, or connection close. For UDP, each datagram is one complete record; the TCP boundary setting is ignored.
6. Configure Xautomation's Xuploader destination IP and port to point to the Radio Metadata server and selected listener port. Confirm the transport on the Xuploader side before testing.
7. Save the input and verify that a track change appears in Radio Metadata.

## Runtime behavior

- TCP mode maintains a listener and supports multiple records per connection for newline or NUL framing.
- Connection-close mode treats the received TCP stream as one record when the sender closes the connection (or after the configured idle timeout).
- UDP mode treats each datagram as one record and processes packets in arrival order through a bounded 128-packet queue. Excess packets are dropped with a warning rather than creating unlimited background tasks.
- UTF-8 text is expected; UTF-8 BOM is accepted.
- TCP buffers and individual records are size-limited. UDP datagrams larger than the maximum UDP payload (65,507 bytes) are discarded.
- Artist and title are split on the first configured separator, so titles may contain the separator later.
- Invalid messages are rejected and logged without stopping the listener. Records are size-checked before UTF-8 decoding, and embedded control characters or blank/control-character separators are rejected.
- Restrict the listener port to the trusted studio/Xuploader network. Do not expose unauthenticated TCP/UDP metadata listeners to the public internet.

## Verification limitation

Automated tests cover TCP framing, UTF-8 handling, separator parsing, input validation, TCP/UDP configuration, and UDP datagram processing. These are representative fixtures, not a packet capture from an actual Xautomation installation. Public documentation does not confirm the transport used by each Xautomation version or its precise byte-level framing. This is a configurable integration path, not yet a verified plug-and-play vendor profile.

To complete live verification, capture one raw message sent by the actual Xautomation/Xuploader installation and confirm transport, framing, encoding, and separator.

## References

- [Xdevel Xautomation communication settings](https://helpdesk.xdevel.com/apps/xautomationxl/docs/impostazioni-comunicazione.html)
- [Xdevel metadata automation / Xuploader](https://www.xdevel.com/en/metadata-automation-en/)
- [MetaRadio supported systems](https://www.mediarealm.com.au/metaradio/)