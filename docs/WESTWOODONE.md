# WestwoodOne Satellite input connector

## Status

**UDP listener and configurable text parser implemented.** Live interoperability with a WestwoodOne receiver has not yet been verified because the vendor and MetaRadio public documentation do not publish a single fixed UDP packet schema.

## Confirmed transport and formats

Media Realm's MetaRadio support page and April 2023 update state that WestwoodOne Satellite now-playing data is accepted over UDP in either DPS= text or comma-formatted data. Westwood One's STORQ 2 documentation separately shows configurable TCP/UDP RBDS output templates, including DPS-style display strings and a sample packet containing title, artist, and duration. The STORQ example is useful context, but it is not proof that every XDS-PRO receiver emits that same payload.

## Configure Radio Metadata

1. In **Input Systems**, add **WestwoodOne Satellite (UDP DPS= / delimited text)**.
2. Set a station ID and a UDP listening port. The default is **54574**; choose a different port if another input already uses it.
3. Set the receiver or metadata adapter to send UDP datagrams to the Radio Metadata server's LAN IP and this port.
4. Leave format on **Auto** when the feed starts with DPS= or is delimited text. Otherwise choose the matching mode.
5. For delimited data, choose the separator and map the zero-based column indexes for title, artist, and optional duration. The default is title column 0, artist column 1, duration column 2.
6. For DPS text, set a regular expression with named groups (?P<title>...) and (?P<artist>...). An optional (?P<duration>...) group is supported. The default pattern expects DPS=Now Playing Title by Artist; adapt it to the actual DPS template.
7. Save the input and wait for a packet. The input reports offline until a valid packet containing both title and artist is received.

## Parser behavior and safety

- One UDP datagram is treated as one metadata update.
- UTF-8 text is expected; a UTF-8 BOM is accepted.
- Datagrams larger than 8 KiB are discarded.
- Delimited parsing uses CSV quoting rules.
- Duration accepts seconds, M:SS, or H:MM:SS.
- Each input binds its own UDP port; duplicate configured ports are rejected in the listener log.
- Restrict the UDP port at the firewall to the receiver or trusted automation network. UDP does not authenticate the sender.

## Verification limitation

Automated tests cover DPS text parsing, configurable regex capture, CSV quoting, delimiter and column mapping, duration parsing, validation, and input configuration. They use representative test packets, not a capture from a live WestwoodOne receiver. Do not treat the default DPS pattern or default column order as a guaranteed WestwoodOne standard. Confirm the actual receiver model, firmware, output configuration, and packet sample before claiming plug-and-play interoperability.

The XDS-PRO user guide also describes a separate PAD/ASYNC serial output. This connector does not implement that serial interface.

## References

- [MetaRadio support: WestwoodOne Satellite UDP input](https://www.mediarealm.com.au/metaradio/support/)
- [MetaRadio April 2023 update](https://www.mediarealm.com.au/articles/metaradio-update-april-2023/)
- [Westwood One STORQ 2 TCP/IP and RBDS setup guide](https://www.westwoodone.com/wp-content/uploads/2021/10/STORQ-2-Metatdata-Setup.pdf)
- [Westwood One XDS-PRO receiver user guide](https://www.westwoodone.com/wp-content/uploads/2021/10/XDS_Pro_Users_Guide.pdf)