# RDS / RBDS Support Plan

## Goal

Build a station-independent **FM Radio Data System (RDS/RBDS) controller** as one part of Radio Metadata. This document covers the FM RDS/RBDS workflow only. The application also supports a separate internet-radio metadata workflow; streaming metadata APIs are not RDS and must not be treated as encoder protocols. DAB and FM audio transmission are out of scope. It must support European RDS and North American Radio Broadcast Data System (RBDS) profiles, with settings stored separately for every station.

This document distinguishes implemented groundwork from features that are not yet available. A configured profile or transport primitive does not mean an encoder is currently being controlled.

## Current implementation status

- Per-station RDS/RBDS profile storage and basic field validation are implemented.
- A preview endpoint is available at `GET /api/rds/{station_id}/preview`.
- Reusable asynchronous TCP and UDP transports and an optional RS-232/USB serial transport exist in `app/rds/transports.py`.
- UECP data-link frame encoding and decoding are implemented in `app/rds/uecp.py`, including address packing, sequence counter, message-length validation, CRC-16, and reserved-byte stuffing.
- UECP message builders in `app/rds/mec.py` now construct Program Service (MEC 0x02) and RadioText (MEC 0x0A) elements, including data-set/PSN addressing, PS padding, RT buffer-control fields, and buffer clearing. These builders currently restrict text to printable ASCII; extended RDS character tables are not implemented.
- `build_message_field` joins complete MEC elements while enforcing the 255-byte UECP message-field limit. Unit tests cover PS, RT, validation, and message-field construction.
- Initial station-bound UECP PS and RadioText live dispatch over TCP, UDP, and serial is implemented with delivery logs; physical encoder verification remains outstanding.
- RT+ title/artist tagging preview is implemented using the RT+ AID and character-position model. The preview is exposed at `POST /api/rds/{station_id}/rtplus/preview` and reports fields that cannot be tagged after the 64-character RadioText limit.
- RT+ ODA group 3A identification, application-group bit encoding, and live RT+ transmission are **not implemented yet**. The preview must not be mistaken for transmitted RT+.
- No encoder has been tested against real hardware. The current preview explicitly reports that no encoder is connected.

## Protocol direction: UECP first

UECP (Universal Encoder Communication Protocol) is the first protocol target because it was designed to harmonize communication between RDS system components from different suppliers. IEC 62106-10 describes its data-link frame, CRC-16 checkword, byte-stuffing, and supported transmission modes. UECP can be carried over supported serial links, USB, TCP/IP, and UDP, but a particular encoder must implement and enable the protocol. This is a compatibility strategy, not a guarantee that every encoder supports UECP.

References:
- [RDS Forum — UECP overview](https://www.rdsforum.org/pages/uecp.html)
- [IEC 62106-10:2021 — UECP](https://webstore.iec.ch/en/publication/65839)
- [UECP frame structure and CRC details](https://standards.iteh.ai/catalog/standards/iec/dda15392-3e72-4232-a21c-5d0fec0b4e20/iec-62106-10-2021)

The transport layer is deliberately separate from protocol framing. The UECP frame layer builds a data-link envelope around a message field, and the first PS/RT MEC builders now create the message elements. The next step is mapping live metadata and saved RDS profiles into these builders, then dispatching frames through configured transports. Vendor-specific ASCII commands and APIs remain separate adapters rather than being incorrectly treated as UECP.

## Functional areas

### Station identity
- PI (Program Identification) code, validated according to the selected regional profile.
- PS (Program Service) name: exactly eight display characters after normalization.
- PTY (Program Type): regional code list and human-readable label.
- TP and TA traffic flags.
- MS music/speech flag.
- DI decoder-identification flags where supported by the selected encoder.

### Dynamic text
- RT (RadioText), with character-set handling and protocol-appropriate length limits.
- RT+ tagging for supported receivers and encoders, including artist and title content items.
- Configurable fallback text when metadata is missing.
- RDS-specific message overrides with optional start/end scheduling, including RadioText and supported PS/PTY changes.
- Text sanitization and safe truncation; do not split multi-byte characters.

### Frequency and network features
- AF (Alternative Frequencies), with validation and encoder capability checks.
- EON (Enhanced Other Networks) configuration where supported.
- CT (Clock Time) only when the encoder and station configuration support it.

### Encoder integrations
Use a driver/adapter interface so the core application does not depend on one vendor:
- UECP over supported serial, TCP, or UDP links.
- Documented vendor-specific TCP, UDP, HTTP, ASCII, or other supported APIs.
- Serial encoder adapters where the deployment host exposes a serial device.
- Software RDS encoder adapters where a supported local encoder process is installed.
- Capability discovery so unsupported fields are disabled instead of silently discarded.

Radio Metadata manages metadata and sends it to a compatible RDS encoder. It does not generate or transmit the FM RF signal and does not replace the transmitter or encoder hardware.

## Per-station configuration

Each station gets its own:
- Region profile (RDS or RBDS).
- PI, PS, PTY, RT defaults, and traffic flags.
- AF list and network/EON settings.
- RT+ enablement and tag mapping.
- Encoder type, connection settings, and enabled state.
- Last-send status, errors, and delivery history.

Secrets such as encoder passwords must not be returned by list/read APIs after saving. Do not log credentials.

## Metadata flow

1. Receive now-playing data from a supported radio playout/automation system.
2. Normalize artist, title, album, duration, and station identity.
3. Apply station-specific rules and live overrides.
4. Build RT and RT+ values using the station's selected regional profile.
5. Validate fields against the selected encoder's capabilities.
6. Encode protocol-specific messages and send through the configured transport.
7. Record success/failure, timestamp, and encoder response without recording secrets.

## Reliability and safety

- Never assume every encoder uses the same protocol or supports every RDS field.
- Validate PI, PS, PTY, AF, RT and RT+ data before sending.
- Rate-limit updates and avoid repeatedly sending unchanged values.
- Retry transient failures with bounded backoff.
- Surface disconnected encoders and delivery errors in System Logs.
- Keep encoder control disabled until the user explicitly configures and enables an adapter.
- Do not expose encoder control endpoints to the public internet without authentication and transport security.

## Delivery phases

1. Define and test regional RDS/RBDS field models and validation.
2. Add persistent per-station RDS profiles and dashboard configuration.
3. Add a read-only preview/simulator for PS, PTY, RT and RT+ output.
4. Implement UECP frame encoding/decoding and protocol message builders with independent test vectors. **Frame encoding/decoding, initial PS/RT MEC builders, and RT+ title/artist tagging preview are implemented and unit-tested. RT+ ODA group encoding and live transmission remain open.**
5. Connect UECP to the TCP, UDP, and serial transports and add encoder configuration.
6. Add capability discovery, delivery logs, bounded retries, and health status.
7. Add additional vendor and software encoder adapters based on documented interfaces.

## Acceptance criteria

- Multiple unrelated stations can have independent RDS profiles.
- RDS and RBDS regional PTY assignments are not mixed.
- Invalid PI, PS, PTY, AF and text values are rejected with useful errors.
- Unsupported encoder fields are clearly reported.
- A failed encoder connection does not stop metadata inputs or other outputs.
- Unit tests cover regional validation, text normalization, RT+ mapping, protocol framing, and adapter failure handling.
- No licensing, trial, activation, or expiration mechanism is introduced.
