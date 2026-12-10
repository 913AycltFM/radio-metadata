# Radio Metadata 1.0.0 Release Plan

## Release track

The project is targeting the first stable release, **1.0.0**. Until the release gates below are met, builds use an explicit pre-release suffix. The first tracked milestone was **1.0.0-alpha.1**; scheduled messaging is included in **1.0.0-alpha.2**; it is not a stable or production-certified release.

Semantic versioning is used: pre-1.0 and alpha builds may change, while 1.0.0 will define the supported public API and compatibility expectations. See https://semver.org/spec/v2.0.0.html.

## Product scope\n\nRadio Metadata 1.0.0 supports two separate workflows: **FM broadcast RDS/RBDS** (including compatible hardware encoder control) and **internet radio metadata** (now-playing information and supported streaming-server integrations). These use different protocols and must remain separate in the architecture and UI. Playout/automation systems may supply metadata to either workflow. DAB and FM audio transmission are out of scope. The alpha.2 scheduler and HTTP output path are early internet-metadata scaffolding; the scheduler must be expanded for RDS fields and both delivery workflows.\n\n## 1.0.0 release gates

A stable release is not published until all required gates are met:

1. **Universal first-run experience**
   - No station-specific names, URLs, shortcodes, counts, slogans, or artwork in defaults.
   - Empty first-run setup with clear connection instructions.
   - Document exactly which input and output integrations are supported.
2. **Working product surface**
   - Every visible navigation item is implemented or removed/marked clearly as planned.
   - RDS/RBDS profiles, playout metadata inputs, FM encoder configuration, RDS scheduling, internet-radio integrations, streaming metadata delivery, delivery logs, settings, and update workflows work end to end.
   - No UI claims a capability that is only a placeholder or preview.
3. **Metadata integrations**
   - Stable normalized metadata model with documented field semantics.
   - At least one production-ready input and output path with integration tests.
   - Retry, timeout, duplicate suppression, and failure reporting are verified.
4. **RDS / RBDS**
   - Keep profile editing and preview clearly separate from live transmission.
   - Implement protocol framing and message builders with test vectors before advertising encoder control.
   - Test supported encoder adapters against documented interfaces and real hardware where available.
   - Never claim universal encoder compatibility; publish a tested compatibility list.
5. **Data safety and security**
   - Database schema migrations and upgrade tests.
   - Explicit backup/restore procedure and uninstall data-preservation tests.
   - Authentication and safe deployment guidance before recommending network exposure.
   - Validate outbound destination handling and avoid leaking secrets in logs.
6. **Installation and operations**
   - Test clean install, in-place update, rollback, restart, logs, version, uninstall, and data preservation.
   - Test supported CPU/OS targets, including Raspberry Pi OS/Ubuntu ARM64 where available.
   - Installer and updater must fail safely and report actionable errors.
7. **Quality and release process**
   - API contract and operator documentation are complete.
   - Automated unit, API, integration, and installer checks pass.
   - A release candidate is tested before publishing immutable tag `v1.0.0`.
   - Publish release notes, supported-platform matrix, known limitations, and upgrade notes.

## Current known gaps (from repository review)

- Only AzuraCast is implemented as an input provider.
- HTTP GET/POST is the only implemented output family.
- Merge Data, Input Scheduling, Data Rules, Artwork Library, Live Overrides, and RadioText+ navigation still leads to placeholder screens. The alpha.2 Message Scheduler stores generic timed metadata overrides, but it is not yet a complete RDS text/encoder scheduler or a full internet-radio scheduling workflow.
- RDS/RBDS profiles and raw TCP/UDP/serial byte transports exist, but UECP framing, RDS message builders, encoder configuration, live dispatch, and hardware verification do not.
- Dashboard has no built-in authentication. Do not expose it directly to the public internet.
- API and installer/updater workflows need broader integration and failure-path tests.
- The first-run station-specific dashboard defaults and branding were removed in the alpha baseline; continue checking for regressions.

## Version policy

- Development milestone: `1.0.0-alpha.N`.
- Functional stabilization: `1.0.0-beta.N`.
- Release verification: `1.0.0-rc.N`.
- Stable release: `1.0.0`, only after every required gate is met.
- After 1.0.0, follow Semantic Versioning for compatible features, fixes, and breaking API changes.

## Non-negotiable project requirements

- No trials, license keys, activation, online license checks, expiration, or license-based feature restrictions.
- Station configuration remains user-owned and independent; no station is preconfigured as the default.
- Do not claim an encoder, playout system, operating system, or hardware platform is supported until the integration has been tested and documented.
