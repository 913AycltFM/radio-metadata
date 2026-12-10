# UECP RDS/RBDS metadata output

Radio Metadata has an initial UECP delivery path for FM RDS/RBDS.

## What is transmitted

For a station with an enabled RDS profile and a matching enabled encoder output, each accepted metadata update sends a UECP frame containing:

- **Program Service (PS):** the station profile's configured eight-character PS name.
- **RadioText (RT):** the current artist and title, formatted as `Artist - Title` (title only when artist is empty).
- **UECP data-link frame:** CRC, escaping, configured site/encoder addresses, and a per-output sequence counter.

The text is transliterated to printable ASCII and RadioText is limited to 64 characters. Live overrides and scheduled messages use the same resolved metadata as the internet output pipeline, so those messages can reach a matching enabled UECP encoder.

## Configure

1. Create and enable an RDS/RBDS profile for the station.
2. Add an RDS output and choose the station it serves (or `*` to accept all stations).
3. Select the encoder's TCP, UDP, or serial connection and enter its connection settings.
4. Configure UECP site and encoder addresses to match the device.
5. Enable the output.

The RDS output Test button checks only the network/serial transport. It does not send a UECP frame.

## Current limits

This is the first UECP PS/RT adapter, not universal encoder compatibility or hardware certification. It does not yet transmit PI, PTY, AF, TP/TA/MS, RT+, or other RDS groups. Encoder models and firmware differ; verify UECP support, address settings, and MEC behavior with the encoder documentation before enabling a production connection. Delivery failures are recorded in the output log.