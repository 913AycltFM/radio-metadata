# RDS / RBDS Support Plan

## Goal

Add a station-independent Radio Data System (RDS) module to Radio Metadata. It must support European RDS and North American Radio Broadcast Data System (RBDS) profiles, with settings stored separately for every station.

This document is an implementation plan, not a claim that encoder transmission is already implemented.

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
- Message overrides with optional start/end scheduling.
- Text sanitization and safe truncation; do not split multi-byte characters.

### Frequency and network features
- AF (Alternative Frequencies), with validation and encoder capability checks.
- EON (Enhanced Other Networks) configuration where supported.
- CT (Clock Time) only when the encoder and station configuration support it.

### Encoder integrations
Use a driver/adapter interface so the core application does not depend on one vendor:
- Network encoder adapters (documented vendor protocols such as TCP, UDP, HTTP, or a supported API).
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

1. Receive now-playing data from a playout or streaming input.
2. Normalize artist, title, album, duration, and station identity.
3. Apply station-specific rules and live overrides.
4. Build RT and RT+ values using the station's selected regional profile.
5. Validate fields against the selected encoder's capabilities.
6. Send changes through the configured encoder adapter.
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
4. Implement the first encoder adapter against a documented, testable protocol.
5. Add adapter capability discovery, delivery logs, retries and health status.
6. Add additional vendor and software encoder adapters based on documented interfaces.

## Acceptance criteria

- Multiple unrelated stations can have independent RDS profiles.
- RDS and RBDS regional PTY assignments are not mixed.
- Invalid PI, PS, PTY, AF and text values are rejected with useful errors.
- Unsupported encoder fields are clearly reported.
- A failed encoder connection does not stop metadata inputs or other outputs.
- Unit tests cover regional validation, text normalization, RT+ mapping and adapter failure handling.
- No licensing, trial, activation, or expiration mechanism is introduced.
