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
| AzuraCast input | Implemented baseline |
| HTTP GET/POST outputs | Implemented baseline |
| Song history and delivery logs | Implemented baseline |
| RDS/RBDS profile CRUD and preview | Implemented; preview only |
| TCP, UDP and serial byte transports | Implemented primitives; no encoder protocol framing |
| Timed generic metadata override | Alpha prototype; not full RDS scheduling |
| Per-field metadata merge engine | Initial tested engine added; not yet wired to station configuration/UI/dispatch |
| StationPlaylist integration | Not implemented |
| Input scheduling | Not implemented |
| Data Rules UI, persistence, API and deterministic transformation/filter engine | Implemented baseline; regex and advanced conditional rules not yet included |
| Artwork Library | Not implemented |
| Live override controls | Not implemented |
| RT+ message builder/tagging | Not implemented |
| UECP encoder protocol | Not implemented |
| Live RDS encoder dispatch | Not implemented |
| Additional internet-radio providers and outputs | Not implemented |
| Authentication and role management | Not implemented |

## Delivery order

The work is delivered in independently testable slices. A roadmap item is only
marked complete after its API, persistence, UI, tests and documentation are
integrated. Hardware integrations additionally require a documented test against
the actual encoder model and firmware. A passing unit test is not hardware
certification.

1. Wire the merge engine into persistent station profiles, API, dashboard and
   metadata dispatch; add conflict/provenance tests.
2. Expand Data Rules with field mapping, text encoding, advanced conditions and rule test tooling.
3. Implement input scheduling and source failover.
4. Complete manual and timed overrides for both output families.
5. Build artwork caching and fallback policies.
6. Complete RDS text/RT+ builders and UECP framing with independent test vectors.
7. Add configurable encoder adapters, delivery status and hardware test matrix.
8. Add playout/automation integrations, including StationPlaylist where its
   documented interface permits.
9. Expand internet-radio provider/output adapters and end-to-end tests.
10. Complete authentication, migration, backup/restore and installation tests
    before the stable 1.0.0 release.

## Compatibility and licensing commitments

- No trial, license key, activation, online license check, expiry or paid feature
  restriction.
- No station-specific defaults.
- Only documented and tested protocols are advertised as supported.
- Vendor-specific integrations use public/documented interfaces; proprietary
  code is not copied.
- FM RDS/RBDS and internet-radio streaming metadata remain separate output
  pipelines sharing a normalized metadata model.
