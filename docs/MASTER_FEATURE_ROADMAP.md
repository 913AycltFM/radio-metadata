# Radio Metadata — Master Feature and Compatibility Roadmap

This is the master delivery plan for expanding Radio Metadata toward the workflow breadth described in the user's MetaRadio feature reference. Radio Metadata is an independent implementation: this plan does not copy proprietary code, imply vendor endorsement, or promise compatibility until an adapter has passed its documented tests.

## Product rules

- Radio Metadata remains free to run: no license keys, trials, activation, subscription checks, or expiration-based restrictions.
- Keep GitHub as the source of truth.
- Preserve the existing private administrator login, database, installer, update workflow, and HTTPS support.
- Keep the product station-neutral and support multiple stations and independent input/output configurations.
- Keep FM RDS/RBDS, internet-stream metadata, HD Radio, and DAB/DAB+ as distinct output pipelines. Do not describe metadata delivery as audio transmission.
- Never claim a vendor integration is supported until its implementation, documentation, and tests are complete.
- Store credentials securely; never return saved secrets in API responses or write them to logs.
- Prefer documented vendor protocols and open standards. Use generic HTTP, TCP, UDP, serial, file, and webhook interfaces where a vendor-specific protocol is unavailable.

## Current repository baseline

The following baseline is based on the code and documentation in the repository at the time this plan was created. It is not a claim of production-grade interoperability.

| Area | Baseline |
|---|---|
| Web application/API | FastAPI dashboard and JSON API |
| Authentication | Private administrator setup/login/session implementation and tests exist |
| Database | SQLite persistence for current application entities; migration/backup lifecycle needs further work |
| Inputs | AzuraCast, HTTP/HTTPS JSON, RSS/Atom, newline-delimited JSON over TCP, local JSON files |
| Metadata engine | Song history capture, metadata merge profiles, per-field priorities/fallbacks, Data Rules |
| Input scheduling | Weekly schedules, IANA time zones, overnight windows, priority/failover logic |
| Message scheduling | Scheduled messages and live overrides exist; broader RDS and streaming output behavior remains |
| Internet outputs | HTTP GET/POST, TCP, UDP, Icecast, SHOUTcast DNAS |
| RDS/RBDS | Profiles, validation/preview, TCP/UDP/serial transport primitives, UECP frame codec and initial PS/RT MEC builders |
| RDS live dispatch | Not complete; no physical encoder has been certified by the repository tests |
| Artwork | Manual artwork rules plus first automatic iTunes Search provider with exact-match validation and persistent positive/negative cache; multi-provider priority, configurable fallback artwork, attribution controls, and locally managed image caching remain |
| HTTPS | Nginx/Let's Encrypt setup and renewal workflow present |
| Other product features | Fingerprinting, program guide, WordPress plugin/player, and many vendor adapters remain future work |

## Delivery phases

### Phase 0 — Reliability, security, and release foundation

- Reconcile README, feature roadmap, release plan, and actual authentication behavior.
- Add/verify database schema migrations and safe upgrade tests.
- Add backup/restore and configuration export/import with secret redaction.
- Review input URL handling and prevent SSRF, unsafe file paths, unbounded payloads, and credential leakage.
- Add bounded retries, timeouts, duplicate suppression, source/output health, structured logs, and useful diagnostics.
- Add station scoping and permission checks to every relevant API.
- Add CI coverage for supported Python versions and a repeatable test/install path.
- Document deployment, upgrade, rollback, and recovery procedures.
- Establish a clear support path with setup/troubleshooting documentation and an issue-reporting process; publish a support email only after the owner supplies the address.

**Exit criteria:** clean CI; migration/restore tests; security tests for credentials, URL access, file paths, and authorization; no release documentation contradicts actual behavior.

### Phase 1 — Core metadata workflow

- Normalize common fields: artist, title, album, duration, artwork, station, show/program, DJ, track ID, asset type, start/end time, source, and provenance.
- Improve merge profiles with field-level source priorities, fallback rules, source health, conflict visibility, and deterministic behavior.
- Expand Data Rules: ordered mapping, cleanup, substitutions, truncation, Unicode/ASCII conversion, conditions, allow/deny filters, asset-type rules, duration thresholds, and preview/test fixtures. Minimum-duration filtering and asset-type allow-lists are now implemented in the core rule engine and dashboard.
- Complete message scheduling with recurrence, date exceptions, time zones, priorities, expiry, manual start/stop, and restoration.
- Complete input scheduling with calendar exceptions, health-aware failover, transition history, and deterministic recovery.
- Add per-station metadata snapshots and delivery status.

**Exit criteria:** deterministic unit/API tests for merge, rule ordering, schedules, failover, overrides, and restoration.

### Phase 2 — Generic input framework and automation integrations

Build a documented adapter interface with validation, test connection, polling/push lifecycle, mapping, health, reconnect/backoff, and safe credential storage.

Initial adapters:
1. AzuraCast (harden and document existing adapter)
2. StationPlaylist Studio
3. RadioDJ
4. mAirList
5. Rivendell
6. RCS Zetta / NexGen
7. PlayIt Live / PlayoutONE
8. SAM Broadcaster
9. NextKast
10. ProppFrexx
11. WideOrbit
12. ENCO DAD / PADapult
13. Dalet
14. Simian / Scott Studio
15. Myriad
16. ZaraRadio
17. VirtualDJ
18. Jazler
19. OmniPlayer
20. Generic HTTP/HTTPS, TCP, UDP, files, RSS, XML, and webhooks
- Implemented: RCS Zetta Lite XML over TCP with a dedicated listener and automated fixture tests. RCS NexGen's documented XML file export is supported through the Generic File input; a dedicated NexGen TCP adapter is not claimed. Live vendor interoperability testing remains outstanding.
- Implemented: native Rivendell PAD JSON TCP client (standard port 34289 and optional extended port 34290), persistent reconnecting feed, current/next metadata mapping, and automated TCP/UTF-8 fixture tests. Live Rivendell interoperability testing remains outstanding.
- Implemented: dedicated SAM Broadcaster PRO XML file reader for the documented HTML Output template; maps title, artist, duration, start time, asset type, and playout ID. Automated fixture tests are included; live vendor interoperability remains outstanding. SAM Broadcaster Cloud is not included.
- Implemented: dedicated Scott Studio SS32 Type-E XML TCP listener; receives SS32 NowPlaying/SS32Event documents, selects the current valid event, and maps title, artist, duration, asset type, category/cart IDs, intro, and trivia. Automated XML/TCP fixture tests are included; live SS32 interoperability remains outstanding. WideOrbit is not included in this connector.
- Implemented: dedicated BSI Simian Pro 2.3 Dynamic HTML `MetaNow` XML file input. Polls the configured destination file and maps Type, StartTimestamp, Duration, Title, Artist, Album, and Filename. Automated fixture tests cover XML parsing, namespaces, duration, file limits, and validation; live Simian interoperability remains outstanding. The separate Simian TCP/UDP PAD output mode is not claimed.
- Implemented: Zenon Media Nowplaying Playlist Export XML Web POST input. The receiver authenticates per-input tokens, accepts XML or multipart XML payloads, and uses configurable current-item and field paths because export templates are connection-specific. Automated representative-XML tests cover mapping, duration, authentication, validation, and payload limits; live Zenon installation/template verification remains outstanding.\n- Implemented: ZaraRadio 1.6.2 `CurrentSong.txt` file input. Supports Mutagen-based ID3 title/artist/album extraction when the current media path is accessible, plus configurable `Title - Artist` and `Artist - Title` filename parsing. Automated tests cover file parsing, both filename orders, ID3 field mapping, file limits, and configuration validation. Historical ZaraRadio log parsing and live installation verification remain outstanding.

- Implemented: Zeno.FM live metadata input. A persistent SSE subscriber connects to the per-station Zeno metadata endpoint, parses the `streamTitle` event field, splits `Artist - Title`, and dispatches changed metadata. Automated tests cover mount validation, event parsing, history recording, and dispatch. The vendor help page documents the endpoint but not its event JSON schema; `streamTitle` is based on a public community client. Live station verification remains outstanding.

- Implemented: WideOrbit Radio Automation input for WO Automation for Radio. Supports the documented Start Play `<nowplaying>` XML format via file polling or TCP push, with optional Stack Change upcoming-title input through a second file or port. Maps artist, title, duration (milliseconds to seconds), media type/category, and cart context. Automated fixture tests cover XML parsing, file mode, history/dispatch, and upcoming-track updates. Live station interoperability remains outstanding.
- In development / protocol details pending: Xdevel X-Automation. Official Xdevel documentation confirms Xautomation sends Artist - Title metadata to a configured Xuploader IP address and port, but the TCP framing and exact payload format are not public. Await a raw TCP capture or vendor specification before implementing a dedicated parser or counting this connector as implemented. See [Xdevel X-Automation research](XDEVEL_XAUTOMATION.md).

Additional candidate inputs from the supplied compatibility reference: Aeron Studio, Arrakis Apex, AudioVault, AxelTech DJPro, BSI/OpX, Breakaway, DJB Automation, Genesys, iMediaTouch, MegaSeg, NPR Composer/PRSS, OtsAV, RadioBOSS, Radio.Cloud, Skylla, Spinitron, Westwood One, Xdevel X-Automation, Zeno.fm, Zenon Media, Live365, Icecast metadata, OpenWeather, ACRCloud, and other documented sources.

Each vendor entry must be tracked as **planned**, **in development**, **implemented**, or **verified with test equipment/service**. Protocol documentation and a test fixture are required before marking implemented.

### Phase 3 — Internet radio and general-purpose outputs

- Complete generic HTTP GET/POST, TCP, UDP, JSON, XML, text-file, and optional FTP/SFTP file delivery.
- Add output templates, field mapping, per-destination filters, retry policy, acknowledgements, and delivery history.
- Harden and interoperability-test Icecast and SHOUTcast.
- Add documented adapters where credentials and vendor access are available: TuneIn, Radioplayer, Triton Digital, StreamGuys, Live365, Zeno.fm, Iono.fm, TundraCast, Cirrus, Studiio, Aiir, and other services from the compatibility reference.
- Provide a documented public JSON API and webhooks with scoped tokens, rate limits, and secret-safe controls.

**Exit criteria:** integration tests against local mock servers plus real-service verification for any vendor marked verified.

### Phase 4 — FM RDS/RBDS live encoder control

- Finish regional RDS/RBDS profiles and validation (including PI, PS, PTY, TP, TA, MS, DI, AF, EON, CT where supported).
- Complete PS, RadioText, RT+ tagging, character-set handling, fallback text, and safe truncation.
- Map normalized metadata, Data Rules, overrides, and scheduled messages into RDS messages.
- Implement UECP message coverage and verify message element layouts against the applicable standard.
- Add encoder configuration, connection test, capabilities, acknowledgements, retries, reconnects, delivery queue, and per-station delivery history.
- Add TCP, UDP, RS-232/serial, and USB serial connection support where the operating system exposes the device.
- Add vendor-specific drivers only from documented protocols: 2wcom, AEV, Audemat, Audessence, BreakawayOne, Deva, Ecreso, Inovonics, Pira, Thimeo/StereoTool, Nautel, Omnia, Orban, Solidyne, and others in the supplied reference.
- Clearly distinguish generic UECP compatibility from vendor-specific protocol support.

**Exit criteria:** standards-based test vectors, transport tests, simulated encoder tests, and documented physical-hardware verification for each certified model/protocol. Never claim all transmitters are compatible.

### Phase 5 — HD Radio, DAB/DAB+, and advanced broadcast metadata

- Design separate output adapters for Xperi/iBiquity HD Radio PSD and Artist Experience.
- Design DAB/DAB+ and DRM adapters for ODR-PadEnc, ITEL, Fraunhofer ContentServer, Paneda, and other documented systems.
- Add output-specific capability models, metadata mapping, delivery health, and test harnesses.
- Keep these adapters independent of the FM RDS/UECP pipeline.

**Exit criteria:** simulator and/or hardware validation for each supported output implementation.

### Phase 6 — Artwork and music fingerprinting

- Expand the initial iTunes Search artwork provider into configurable provider selection and priority, attribution/terms notes, cache expiry controls, fallback artwork, and managed local image caching; retain manual overrides as highest priority.
- Validate remote URLs and image content; enforce size/type limits and safe download behavior.
- Add optional ACRCloud fingerprinting as an external service integration. It must be opt-in and clearly disclose that provider credentials and provider terms may apply; the Radio Metadata application itself remains free.
- Add confidence thresholds, match review, and safe behavior when no match is found.

**Exit criteria:** provider adapter tests, cache lifecycle tests, invalid-image/URL tests, and fingerprint match/no-match tests.

### Phase 7 — Song history, program guide, website, and mobile integrations

- Expand searchable song history with retention settings, pagination, export, and embeddable widget.
- Add program/show schedule management, recurring and multi-week guides, exceptions, and public read-only endpoints.
- Build an independently maintained WordPress plugin for program guide, JSON API integration, player, current/previous songs, and artwork.
- Provide framework-neutral embed widgets and documented API examples for non-WordPress sites and mobile apps.
- Add timezone-aware display and accessible, responsive UI.

**Exit criteria:** API/UI tests, WordPress compatibility tests, embed security tests, and documented integration examples.

### Phase 8 — Compatibility expansion and certification

Track every input/output from the supplied reference in a compatibility matrix. For each system record:
- product/vendor and version/model;
- input or output direction;
- protocol and required configuration;
- credential/connection requirements;
- implemented adapter and supported fields;
- automated test coverage;
- simulator, service, or physical-hardware verification;
- known limitations and last verified date.

Candidate output systems from the reference include UECP encoders, 2wcom C02, AEV Evo, Audemat FMB series, Audessence, BreakawayOne, Deva SmartGen, Ecreso, Inovonics, Pira, StereoTool, Nautel, Omnia families, Orban Optimod/Opticodec, Solidyne, Aiir, All In Media, BUTT, CBAA, Cirrus, DreamEncoder, DTS AutoStage, Futuri, Fraunhofer, HTTP endpoints, Icecast, Iono.fm, JSON/text files, NPR Composer, ODR-PadEnc/ITEL, Pathfinder, Paneda, Radioplayer, SecureNet, Shoutcast, SiriusXM, Spinitron, StreamGuys, StreamS, Studiio, Telos Z/IP Stream, Triton Digital, TundraCast, TuneIn, Xdevel CasterX, and Xperi HD Radio.

## Suggested implementation order

1. Phase 0 reliability/security/release foundation.
2. Phase 1 metadata workflow completion.
3. Phase 2 generic input framework, then StationPlaylist and other high-value automation adapters.
4. Phase 3 general-purpose outputs and streaming integrations.
5. Phase 4 RDS/RBDS live UECP and encoder adapters.
6. Phase 6 artwork and optional fingerprinting.
7. Phase 7 song history/program guide/WordPress.
8. Phase 5 HD Radio and DAB/DAB+.
9. Phase 8 compatibility expansion and verification.

The order can be adjusted based on available protocol documentation, test hardware, service credentials, and user priorities. Do not block generic open-protocol work on vendor partnerships.

## Acceptance and status policy

- **Planned:** documented target only.
- **In development:** code exists but acceptance tests are incomplete.
- **Implemented:** code, documentation, and automated tests pass for the documented protocol behavior.
- **Verified:** tested against the named vendor service, simulator, or physical model/version; verification date and limitations recorded.

A protocol family does not automatically certify every device that implements it. In particular, UECP support does not mean every RDS encoder supports UECP, and generic HTTP/TCP support does not mean a proprietary vendor service is supported.

## Explicit non-goals

- No licensing, trial, activation, or expiration enforcement.
- No FM RF generation or replacement for transmitter/encoder hardware.
- No claim of universal compatibility without evidence.
- No bundling of paid third-party services as if their usage were free. Optional providers such as ACRCloud may require user-supplied credentials and separate provider terms.


## Appendix A — Complete supplied compatibility reference

This appendix preserves the names supplied for the product-planning reference. These are **research and planning targets**, not a claim that Radio Metadata currently integrates with them. Some entries may be vendors, products, protocols, platforms, or services rather than a single adapter. Before implementation, identify the exact product/version, direction (input/output), protocol, licensing/credential requirements, and test method. Track each independently using the status policy above.

### A1. General supported-systems reference

Omnia; Zetta; iMediaTouch; Arrakis Apex; Axia Pathfinder; HD Radio; AxelTech DJPro; Inovonics; TundraCast; AudioVault; WordPress; iono.fm; Nullsoft Shoutcast; Rivendell; Westwood One; Solidyne RDS; Skylla; Stereo Tool; Genesys; Aeron Studio; mAirlist; DJB Automation; All In Media; Tune In; Stream Guys; NPR; DTS AutoStage; Xdevel – CasterX and XAutomation; Live365; Myriad 5 Playout; AEV RDS; Securenet; Triton Digital; BW Broadcast; Audessence; RDS Pira; ProppFrexx; XAutomation; ACR Cloud; Dalet; StreamS; SamBroadcaster; OmniPlayer; Spinitron; NextKast; BUTT; Open Digital Radio ODR-PadEnc; Station Playlist; BSI; BSI OpX; IceCast; BreakawayOne; Studiio; ENCO DAD; DreamEncoder; RDS; OtsAV; iAutomate; Telos Zip Stream; 2wcom; Futuri Streaming; MegaSeg; Nautel; Playout One; OpenWeather API; Jazler; RadioDJ; Deva Broadcast; Zenon Media; Zeno.fm; ZaraRadio; Paneda; Radioplayer; AzuraCast; Radio.Cloud; WideOrbit; PlayIt Software; Orban; SiriusXm; Fraunhofer.

### A2. Input systems and sources

ACRCloud; Aeron Studio; Arrakis Apex; AudioVault; AxelTech DJ Pro; AzuraCast; BreakawayCD; BSI OpX; Dalet 5.1e (Update 22); Dalet Galaxy; DJB Automation; ENCO DAD & ENCO PADapult; Generic File, TCP and HTTP; Genesys; iAutomate; Icecast Metadata Input; iMediaTouch; Jazler RadioStar 2 and Jazler SOHO; Live365; mAirList; MegaSeg; Myriad OCP; NextKast OnAir; NowPlaying2; NPR Composer 2; NPR PRSS MetaPub; OmniPlayer; OpenWeather; OtsAV Radio; PlayIt Live; PlayoutONE Pro; PlayoutONE Standard (free); ProppFrexx OnAir; Radio.Cloud; RadioBOSS; RadioDJ; RCS NexGen; RCS Zetta; Rivendell; RSS Feed; SAM Broadcaster; Scott Studio SS32; Simian Pro 2.3; Smarts Broadcast Systems Skylla; Spinitron; StationPlaylist Studio; Virtual DJ; WestwoodOne Satellite; WideOrbit Radio Automation; Xdevel X-Automation; ZaraRadio 1.6.2; Zeno.FM; Zenon Media.

### A3. Output systems and destinations

**WordPress and RDS/encoder outputs:** MetaRadio WordPress Plugin; UECP RDS Encoders; 2wcom C02 RDS Encoder; AEV Evo RDS Encoder (SNMP); Audemat FMB80 & FMB50; Audessence RDS Encoder; BreakawayOne RDS Encoder; Deva SmartGen RDS Encoders; Ecreso RDS Encoder; Inovonics RDS Encoder; Pira RDS Encoders; Thimeo StereoTool RDS Encoder; Nautel RDS Encoder; Omnia9sg; Omnia9XE; Omnia7; Omnia 9 RDS; Omnia Forza; Omnia for Nautel; Orban Optimod; Solidyne; Custom RDS ASCII Output.

**Other outputs and services:** Aiir CMS; All In Media Radio App API; BreakawayOne HD Cores; BUTT Streaming Encoder; CBAA Community Radio Plus App; CBAA Digital Radio Project; Cirrus Streaming; Custom TCP & UDP Output; Custom Text Files (+ FTP Upload); DreamEncoder; DTS AutoStage; Futuri Streaming; Fraunhofer DAB/DRM ContentServer; HTTP GET & POST Endpoints; Icecast; Iono.fm; JSON files (+ FTP Upload); NPR Composer (Add to Playlist); ODR-PadEnc & ITEL DAB and DAB+ encoders; Omnia.9 Streaming; Omnia.9s Streaming; Orban Opticodec; Pathfinder Core (Memory Slots); Paneda DAB; Radioplayer; SecureNet DCS; Shoutcast; SiriusXM; Spinitron; Streamguys Icecast; StereoTool Streaming; StreamS; Studiio; Telos Z/IP Stream; Thimeo StereoTool Streaming; Track History XML & HTML Song History; Triton Digital Station Manager; Triton Digital Icecast; TundraCast; TuneIn Radio; Xdevel CasterX; Xperi/iBiquity HD Radio; Xperi HD Radio Artist Experience; Xperi HD Radio PSD.

### A4. Interpretation and tracking rules

- Preserve source spelling and product naming in this reference; normalize names only in a separate vendor/product registry so aliases remain traceable.
- A repeated name in more than one section does not imply one shared adapter. Record input and output capabilities separately.
- Generic protocols (HTTP, TCP, UDP, files, RSS, XML, FTP) are reusable integration mechanisms, not automatic certification of every vendor using them.
- “Supported systems” in this appendix means “included in the supplied research scope” until an individual compatibility-matrix entry reaches **implemented** or **verified**.
- OpenWeather and ACRCloud are external data/service integrations, not radio automation systems. ACRCloud remains optional and may require separate provider credentials and terms.
- HD Radio, DAB/DAB+, DRM, and FM RDS/RBDS require separate output adapters and verification; listing a platform does not imply Radio Metadata generates or transmits RF/audio.
