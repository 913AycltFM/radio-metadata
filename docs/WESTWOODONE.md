# WestwoodOne Satellite input connector research

## Result

**Status: receiver-specific protocol details required.** Radio Metadata does not yet claim a native WestwoodOne Satellite connector.

## What is confirmed

Media Realm's April 2023 MetaRadio release note says MetaRadio accepts Westwood One satellite receiver now-playing data via UDP, in either a `DPS=` format or a comma-formatted format. Its support page repeats those two UDP options.

The official Westwood One/X-Digital XDS-PRO satellite receiver user guide describes a PAD (Program Associated Data) port that relays song and artist information carried with the audio. The port is an asynchronous serial output on a DB-9 connector, 8 data bits, no parity, no hardware flow control, with a variable rate up to 115.2 kbps. The guide does not specify the PAD message grammar or document a UDP output mode.

Westwood One's separate STORQ 2 RBDS setup guide documents configurable TCP/UDP packets for the STORQ automation software, with a default `${TITLE};${ARTIST}` template and examples using `DPS = ...`. That is a STORQ software output, not proof of the XDS-PRO receiver's serial PAD framing.

## What is not established

- Whether the station's receiver is an XDS-PRO1Q, XDS-PRO4Q, Wegener, or another model/generation.
- Whether the actual integration is serial PAD output or a UDP feed produced by a separate receiver/adapter.
- The exact PAD serial line format, message terminator, and event framing.
- The exact comma-separated UDP field order and delimiter escaping rules.
- Whether the `DPS=` UDP format contains a combined display string or separately delimited title and artist fields.

## Implementation decision

Do not assume the STORQ 2 `${TITLE};${ARTIST}` template is the same as the satellite receiver PAD output. Do not assume the XDS-PRO serial PAD output is UDP. A native adapter needs the actual receiver model, selected output interface, and at least one captured current-track message.

## What is needed to proceed

1. Exact receiver model and firmware (for example XDS-PRO1Q/PRO4Q or other WestwoodOne/Wegener receiver).
2. Which physical/network output is configured: PAD/ASYNC serial, UDP, or an external metadata adapter.
3. A sample captured message including visible delimiters and line endings; for serial, include baud rate.
4. If UDP is used, confirm the configured destination port and whether the receiver sends `DPS=` or comma-formatted data.

Once supplied, implement the matching serial or UDP listener and parser, with explicit message limits, field mapping, tests, and setup documentation.

## References

- [MetaRadio April 2023 update](https://www.mediarealm.com.au/articles/metaradio-update-april-2023/) — documents WestwoodOne Satellite input over UDP in `DPS=` or comma format.
- [MetaRadio support page](https://www.mediarealm.com.au/metaradio/support/) — repeats the supported UDP formats.
- [Westwood One XDS-PRO Satellite Receiver User Guide](https://www.westwoodone.com/wp-content/uploads/2021/10/XDS_Pro_Users_Guide.pdf) — documents the receiver's PAD/ASYNC serial output port and electrical/serial framing characteristics, but not the PAD message grammar.
- [Westwood One STORQ 2 TCP/IP and RBDS Setup Guide](https://www.westwoodone.com/wp-content/uploads/2021/10/STORQ-2-Metatdata-Setup.pdf) — documents configurable TCP/UDP metadata packets for STORQ 2 automation software; not the XDS-PRO receiver PAD interface.
