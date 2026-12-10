# Radio Metadata feature-parity implementation plan

This plan targets the practical workflow of MetaRadio while using an independent
implementation and documented interfaces. It covers both FM RDS/RBDS and internet
radio metadata. It does not imply source-code copying or guaranteed compatibility
with every vendor.

## Product areas

1. **Inputs and automation integrations** — multiple independent source connections,
   polling/push updates, source health, reconnect behavior, StationPlaylist and other
   documented playout integrations.
2. **Metadata merge** — group multiple sources into one station output; configure
   independent source priority per field; fallback values; provenance and conflict
   visibility.
3. **Data rules** — ordered transformations, field mapping, cleanup, truncation,
   text encoding, conditional rules, allow/deny filters and test previews.
4. **Input scheduling** — date/time windows, weekly recurrence, station-specific
   schedules, priority, enable/disable and deterministic fallback when a source is
   unavailable.
5. **Message scheduling and live overrides** — timed RDS RadioText/PS changes and
   internet now-playing overrides; manual start/stop; automatic restoration; clear
   separation between metadata changes and audio playout.
6. **Artwork library** — artwork lookup/import, station-specific artwork policies,
   cache, fallback image and safe URL validation.
7. **FM RDS/RBDS** — regional PI/PTY validation, PS, RadioText, RT+, AF, TP/TA/MS,
   supported additional groups, UECP framing, encoder profiles, TCP/UDP/serial
   transports, acknowledgements, retries and per-encoder capability reporting.
8. **Internet radio** — normalized now-playing fields, AzuraCast and additional
   streaming-server integrations, artwork, metadata outputs, stream/server-specific
   delivery and delivery history.
9. **Operations** — dashboard, API, terminal commands, system logs, import/export,
   backup/restore, authentication, safe updates and migration tests.

## Implementation status

| Feature | Current status |
|---|---|
| AzuraCast input | Alpha polling and CRUD; non-persistent connection test and dashboard test action added; authentication, broader health telemetry, retries, and production integration testing remain |
| HTTP GET/POST outputs | Alpha implementation; real-destination and reliability testing remains |
| Song history and delivery logs | Baseline implemented; retention and failure-path tests remain |
| RDS/RBDS profile CRUD and preview | Implemented; preview only, no live encoder dispatch |
| TCP, UDP and serial byte transports | Implemented primitives; no encoder protocol framing |
| Timed generic metadata override | Alpha prototype for HTTP outputs; not complete RDS or streaming-server scheduling |
| Per-field metadata merge | Explicit source groups, per-field priorities, fallbacks, persistence/API/UI, preview, and live dispatch integrated; unavailable-source failover and overlapping-profile semantics need hardening |
| Data Rules | Persistence, API, dashboard create/edit/list/delete, sample-metadata preview, deterministic transforms/filters, and live dispatch integrated; advanced conditions and broader integration coverage remain |
| Input scheduling | Weekly recurrence, IANA time zones, overnight windows, priority-based online failover, persistence/API/UI, and live metadata source selection implemented; date exceptions and broader integration tests remain |
| StationPlaylist integration | Not implemented |
| Artwork library/cache | Not implemented |
| Manual live overrides | Not implemented as a complete cross-output workflow |
| RT+ message builder/tagging | Not implemented |
| UECP encoder protocol | Not implemented |
| Live RDS encoder dispatch | Not implemented |
| Additional internet-radio providers and streaming-server outputs | Not implemented |
| Authentication and role management | Not implemented |
| Database migrations and backup/restore | Incomplete |

## Delivery order

1. Stabilize current merge and Data Rules features with API tests, clear station
   grouping, editing, previews, and reliable live-dispatch behavior.
2. Harden Input Scheduling with date/holiday exceptions, API failure-path coverage,
   and end-to-end verification of schedule transitions and source failover.
3. Complete manual and timed overrides separately for RDS/RBDS and internet metadata.
4. Harden the AzuraCast input and HTTP output paths with integration tests, retries,
   timeouts, duplicate suppression, and secret-safe logs.
5. Build RDS text/PS message builders and UECP framing with independent test vectors.
6. Add configurable encoder adapters, delivery status, capability handling, and
   an actual hardware compatibility test matrix.
7. Add documented playout/automation integrations, including StationPlaylist where
   its documented interface permits.
8. Build artwork caching, lookup/import, and fallback policies.
9. Expand internet-radio provider/output adapters and end-to-end tests.
10. Complete authentication, migrations, backup/restore, updater hardening, and
    installation/platform tests before stable 1.0.0.

A roadmap item is only complete after its persistence, API, UI, tests, and
documentation are integrated. Hardware integrations additionally require a
documented test against the actual encoder model and firmware. A passing unit
test is not hardware certification.

## Compatibility and licensing commitments

- No trial, license key, activation, online license check, expiry, or paid feature
  restriction.
- No station-specific defaults.
- Only documented and tested protocols are advertised as supported.
- Vendor-specific integrations use public/documented interfaces; proprietary
  code is not copied.
- FM RDS/RBDS and internet-radio streaming metadata remain separate output
  pipelines sharing a normalized metadata model.
