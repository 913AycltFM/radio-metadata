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
| Configurable vendor integration profiles | **Configurable transport adapter implemented for Arrakis APEX, Dalet Galaxy, Genesys, iAutomate Radio, Live365, and Radio.Cloud.** Each profile can poll a station-configured JSON/XML file, documented HTTP/HTTPS JSON/XML endpoint, or newline-delimited TCP JSON service, with editable field mapping and normal metadata dispatch. This is not a claim of six verified native vendor protocols; each profile still needs a real station export/endpoint and vendor-specific validation. See [vendor integration profiles](VENDOR_PROFILES.md). |
| Aeron Studio | Implemented as a dedicated dashboard connector using Aeron Studio's automated XML destination-file export. Configure Tools → Preferences → Automation → Export HTML / XML / Text, activate an XML template, and point its destination file at the configured path. XML element paths are configurable because Aeron templates are customizable; automated fixture tests cover file polling, field mapping, and metadata normalization. Live Aeron Studio interoperability remains unverified until tested against a station-generated export. |
| AxelTech DJ Pro | Implemented as a configurable XML file input using the DJ Pro OnAir XML output. The vendor documents an OnAir XML file containing the playing item and next playlist items, but not a universal element schema; users map paths from their generated file. Automated fixture tests cover field mapping, duration normalization, and saved configuration. Live verification against a station-generated file remains outstanding. See [AxelTech DJ Pro setup](AXELTECH_DJ_PRO.md).
| Genesys | Research blocked / no native connector claimed. The available MetaRadio compatibility catalogue and legacy Arctic Palm CSRDS list name Genesys as a supported automation source, but neither publishes a Genesys-specific export setup, transport, framing, authentication, or now-playing payload. Public searches for Genesys documentation predominantly return unrelated Genesys contact-center products; those APIs and exports must not be treated as radio-automation interfaces. Need the exact radio product/vendor/version plus its metadata export instructions or a real captured sample before implementation. See [Genesys research](GENESYS.md). |
| Arrakis APEX / APEX Cloud | Research blocked / no native connector claimed. Current Arrakis product material describes APEX Cloud with a local Automation Engine and title/artist metadata delivery to supported streaming providers, but does not document a third-party now-playing export endpoint, protocol, destination settings, or payload. The publicly available 2018 APEX manual covers the earlier APEX on-air software and is not a specification for current APEX Cloud. Legacy New~Wave/Digilink XML must not be reused as an APEX profile. Need the exact product generation/version plus vendor instructions or a real output sample with transport/framing. See [Arrakis APEX research](ARRAKIS_APEX.md). |
| BreakawayCD | **Configurable MQTT JSON input implemented.** Supports broker host/port, exact topic, QoS, optional TLS and username/password, destination station ID, and configurable nested JSON field mapping. The official product page confirms MQTT now-playing output, but does not publish the exact topic/payload schema or active-deck semantics; therefore this is a configurable MQTT adapter, not yet a verified plug-and-play BreakawayCD protocol profile. A real installation sample is still needed to publish a tested default mapping. See [BreakawayCD integration](BREAKAWAYCD.md). |
| iAutomate Radio | Research blocked / no native connector claimed. MetaRadio's January 2019 release note confirms an iAutomate Radio integration existed, but says the vendor website contained little information and publishes no transport, file format, API, authentication, or payload details. The linked vendor site was not accessible during this review. Do not confuse this radio-automation product with unrelated IT-operations products also named iAutomate. See [iAutomate Radio research](IAUTOMATE_RADIO.md). Vendor setup instructions or a real sample/export with transport details are required. |
| Live365 | Research blocked for inbound retrieval. Official Live365 help documents sending metadata from a station's automation/encoder into Live365 (for example Icecast title streaming), but no public documented API/feed for Radio Metadata to retrieve a station's current Live365 track was located. Live365's own broadcaster feedback portal still lists external broadcaster API access for current-song retrieval as under consideration. Do not scrape the private player API or assume the encoder ingestion protocol is a retrieval API. See [Live365 research](LIVE365.md). A vendor-published read API or a supported stream metadata endpoint is required. |
| NowPlaying2 | **Configurable JSON file input implemented.** Reads the current-track JSON file written by the Now Playing desktop app, with editable field mapping for artist, title, album, artwork URL, and duration. The app writes the file when its desktop client is running and connected to a track source; use a shared/mounted folder when Radio Metadata runs on another computer. Automated fixture tests cover parsing and configuration. The exact MetaRadio NowPlaying2 proprietary protocol remains undocumented, and live interoperability has not yet been tested. See [NowPlaying2 integration](NOWPLAYING2.md). |
| WestwoodOne Satellite | **Configurable UDP input implemented.** Dedicated UDP listener accepts one bounded UTF-8 datagram per update. Auto-detects DPS= text or delimited/CSV text; DPS mode uses a configurable regex with named title/artist groups, while delimited mode supports configurable separator and zero-based title/artist/duration column mapping. Automated parser/configuration tests are included. MetaRadio documents the UDP modes but not a universal packet schema, so default regex/column order are starting points only; live receiver packet verification remains outstanding. The separate XDS-PRO PAD/ASYNC serial interface is not implemented. See [WestwoodOne integration](WESTWOODONE.md). |
| Xdevel X-Automation / Xuploader | **Configurable TCP and UDP text listeners implemented.** Supports Artist–Title parsing with a configurable separator; TCP framing can be newline, NUL byte, or connection-close, while UDP treats each datagram as one record. Dashboard transport selection, listener lifecycle/reconfiguration, input validation, and automated parser/configuration tests are included. Xdevel confirms the Xautomation-to-Xuploader IP/port metadata path and Xuploader TCP/UDP capability, but does not state which transport Xautomation uses by default or publish exact framing. Live verification with an actual Xautomation/Xuploader capture remains outstanding. See [Xdevel integration](XDEVEL_XAUTOMATION.md). |
| Radio.Cloud | Research blocked pending a vendor integration specification. Public Radio.Cloud material confirms a dashboard can display current-file/now-playing and playout status, and MetaRadio lists Radio.Cloud as an input, but no public external API, webhook, file export, TCP/UDP protocol, authentication method, or sample payload for third-party now-playing retrieval was located. See [Radio.Cloud research](RADIO_CLOUD.md). Need vendor-provided API/export instructions or a real metadata sample and transport details. |
| Dalet Galaxy | Research blocked / no native current-on-air connector claimed. Dalet Galaxy five WebService3 provides an authenticated GraphQL API for assets, configuration (including playout stations and studios), metadata operations, and metadata-change subscriptions. The published schema does not document a query or subscription that returns the currently playing radio item or a playout event feed, nor a documented now-playing export payload/transport. See [Dalet Galaxy research](DALET_GALAXY.md). A real Galaxy installation's GraphiQL schema, vendor integration instructions, or a captured now-playing export is required before implementation. |
| BSI OpX | Implemented as a dedicated XML PAD file polling reader with configurable XML element paths, bounded 64 KiB reads, duration normalization, song-history capture, and metadata dispatch. Automated representative XML file fixtures are included; live OpX interoperability and station-specific XML element paths remain unverified. The manual also documents direct IP output, but does not specify transport or message framing; that path remains pending protocol verification. See [BSI OpX setup](BSI_OPX.md). |
| Generic metadata inputs | AzuraCast, HTTP/HTTPS JSON and XML (GET/POST, Basic/Bearer, headers, nested mapping), RSS/Atom field mapping, newline-delimited JSON over TCP, local JSON/XML files, StationPlaylist Studio XML files, RadioDJ Now Playing Info text-file export, and Icecast status JSON per mountpoint are implemented with polling and connection tests. Vendor-specific automation adapters, retries, SSRF hardening, and production integration tests remain |
| NPR Composer 2 (legacy) | Implemented as a polling input using the public NPR Composer widget `now` API and a 24-character UCS/widget ID; maps current song, album artwork, duration, and current program details. Composer 2 has been retired in favor of NPR Cadence, so live availability of existing legacy widget IDs must be confirmed by each station; NPR vendor interoperability remains unverified. |
| NPR PRSS MetaPub | Implemented as a National RadioDNS PI XML polling input using the ContentDepot PI endpoint, NPR-issued API client ID header, SI-derived FQDN and service ID, and configurable IANA timezone. Parses the active programme and programmeEvent, contributor, description, artwork, duration, and next event. NPR-issued access and live vendor interoperability must be verified by each station. |
| OmniPlayer | Implemented as a dedicated polling connector for the OmniPlayer Now Playing XML file. Uses configurable XML element-path mapping for title, artist, album, duration, artwork, and other supported metadata. The vendor documentation confirms the XML-file workflow but does not publish a universal XML schema; map paths from the station's actual exported file. Live OmniPlayer interoperability verification remains outstanding. |
| OpenWeather | Implemented as a polling input for the official Current Weather API (`/data/2.5/weather`) using station-configured coordinates, OpenWeather API key, units, and language. Maps current condition, temperature, location, feels-like temperature, humidity, wind, and condition icon into station metadata. Requires an OpenWeather account/API key; current-weather API availability and account limits depend on the user's OpenWeather plan. Live account interoperability verification remains outstanding. |
| PlayIt Live | Implemented as a polling reader for the built-in Tools → Now Playing Text File target. Configure the documented template placeholders for artist, title, genre, duration, track type, and UTC start time; the target file path and field separator are configurable. Automated fixture tests pass; live PlayIt Live interoperability remains unverified. |
| PlayoutONE Pro | Implemented as a dedicated TCP push listener for the PlayoutONE Monitor MetaRadio output. Supports one bounded XML document per connection, configurable XML element-path mapping, duration normalization, and immediate metadata history/output dispatch. Default listener port is 3601; each configured input uses a unique port. Automated representative-XML tests pass; live PlayoutONE Pro interoperability and the exact XML field paths remain to be verified against an actual station feed. |
| PlayoutONE Standard (free) | Implemented as a polling reader for the PlayoutONE Monitor Text File output. Uses the documented Standard-compatible Artist, Title, Album, and AirtimeUTC tags with a configurable delimiter; reads the configured UTF-8 file and dispatches metadata/history. Automated representative-file tests pass; live PlayoutONE Standard interoperability remains unverified. This is separate from the Pro TCP/XML connector. |
| ProppFrexx OnAir | Implemented as a polling reader for the text file written by ProppFrexx's documented Streaming.OnSongTitleChange event and EXEC_WRITE_FILE command. Uses documented current-track artist/title/album/start-time macros with a configurable delimiter. Automated representative-file tests pass; live ProppFrexx OnAir interoperability remains unverified. |
| RCS NexGen | Implemented through the Generic File XML input using NexGen's documented XML export and configurable element-path mapping. The file-based workflow is documented; exact XML element paths must be mapped from the station's real export. Automated generic XML reader tests pass; live NexGen interoperability remains unverified. A dedicated NexGen TCP push adapter is not claimed. |
| RCS Zetta | Implemented: dedicated TCP receiver for Zetta Lite XML Now Playing Export. Selects the CURRENT LogEvent and maps title, multiple artists/albums, duration, asset type, and timezone-aware play timestamp. Automated fixture tests cover parsing and TCP delivery; live Zetta interoperability remains unverified. ZettaCloud HTTP JSON/XML Live Metadata is a separate format and is not claimed. |
| Rivendell | Implemented: native PAD JSON TCP client for ports 34289 (standard) and 34290 (extended). Maintains a persistent connection with automatic reconnect; maps current artist/title/album, duration, timestamp, cart identifiers, on-air state, and next title. Automated tests cover JSON mapping and split UTF-8 TCP delivery; live Rivendell interoperability remains unverified. |
| SAM Broadcaster PRO | Implemented: dedicated reader for the documented SAMBroadcaster XML file generated by SAM's HTML Output feature. Maps title, artist, duration, start time, asset type, and playout ID. Automated fixture tests cover XML parsing and metadata recording; live SAM Broadcaster PRO interoperability remains unverified. SAM Broadcaster Cloud is not claimed. |
| Smarts Broadcast Systems Skylla | Implemented as a native TCP/XML push input. Skylla's vendor-configured external program connects to the configured Radio Metadata TCP port and sends its standard XML now-playing document. XML element paths are configurable because the public setup guide does not publish the schema. Automated representative-XML tests cover parsing and dispatch; the actual Skylla XML sample and connection-close behavior must be confirmed with Smarts before claiming live interoperability. See [Skylla setup](SKYLLA.md). |
| Scott Studio SS32 | Implemented: dedicated TCP listener for the documented SS32 Type-E XML push workflow. Parses the NowPlaying/SS32Event XML structure and maps the current valid event's title, artist, duration, asset type, category/cart IDs, intro, and trivia. Automated XML/TCP fixture tests are included; live SS32 interoperability remains unverified. WideOrbit is not claimed. |
| WideOrbit Radio Automation | Implemented for WO Automation for Radio using documented Start Play XML events via file polling or TCP client-to-server push. Supports the documented `<nowplaying>` XML shape, artist/title, duration conversion from milliseconds, media type/category, cart context, and optional Stack Change upcoming-title updates through a second file or TCP port. Automated parser, validation, history, dispatch, and upcoming-track tests pass. Live WideOrbit installation verification remains outstanding. |
| Zeno.FM | Implemented as a persistent HTTPS Server-Sent Events subscriber to Zeno's public per-station metadata subscription endpoint. Uses the configured mount point and maps the `streamTitle` event value into artist/title when formatted as `Artist - Title`. Automated parser, validation, metadata-recording, and dispatch tests pass. The vendor help page documents the metadata endpoint but does not publish the event JSON schema; the `streamTitle` field is based on a public community client implementation. Live station verification remains outstanding. |
| Zenon Media | Implemented as an authenticated HTTP XML push receiver for the documented Nowplaying Playlist Export Web POST workflow. XML item path and field mapping are configurable because Zenon templates are connection-specific; supports optional next-title mapping, duration conversion, 64 KiB request limits, and token rotation. Automated fixture tests pass; live Zenon installation and station-template verification remain outstanding. |
| ZaraRadio 1.6.2 | Implemented: polls the documented `CurrentSong.txt` output file. Supports ID3 title/artist/album extraction from accessible media paths and configurable `Title - Artist` / `Artist - Title` filename parsing. Uses Mutagen for tag reading; automated fixture tests cover parsing, mapping, file limits, and validation. ZaraRadio historical log parsing and live hardware/software verification remain outstanding. |
| BSI Simian Pro 2.3 | Implemented: dedicated polling input for Simian's documented Dynamic HTML `MetaNow` XML destination file. Maps Type, StartTimestamp, Duration, Title, Artist, Album, and Filename; supports UTF-8 XML, namespaces, bounded file reads, and duration normalization. Automated fixture tests pass; live Simian Pro 2.3 interoperability remains unverified. The documented TCP/UDP PAD option is not claimed by this file connector. |
| OtsAV Radio | Implemented as a polling reader for OtsAV's daily Play Log in CSV or TXT format. Supports directory or exact-file paths, daily log discovery, configurable CSV delimiter/header/column mapping, configurable TXT named-group regex, timezone-aware play timestamps, and bounded tail reads. OtsAV documentation confirms CSV/TXT play-log support but does not publish a universal record schema; live station interoperability remains outstanding. |
| HTTP/TCP/UDP/Icecast/SHOUTcast metadata outputs | HTTP GET/POST, TCP/UDP, Icecast `/admin/metadata` mount updates with Basic authentication and positive response parsing, SHOUTcast `admin.cgi` stream updates, bounded retries for transient failures, automatic dispatch, test sends, secret-safe API responses, and delivery logs are implemented; real-server interoperability and reliability testing remain |
| Song history and delivery logs | Persistent history, station filtering, text search across artist/title/album, bounded pagination, a public station-scoped JSON API, and a responsive searchable HTML iframe embed are implemented; retention and failure-path tests remain |
| RDS/RBDS profile CRUD and preview | Implemented; enabled profiles now feed the initial UECP PS/RadioText output path |
| TCP, UDP and serial byte transports | Implemented primitives and initial UECP framing/dispatch; model-specific hardware verification remains |
| Timed scheduled messages | One-time and weekly recurring station messages, IANA time zones, overnight windows, station/global scope, persistence/API/UI, and live dispatch are implemented for generic HTTP outputs and matching enabled UECP RDS outputs; streaming-server-specific scheduling remains |
| Manual live overrides | Persistent per-station live overrides, enable/disable, expiry, clear/restore, and dispatch priority are implemented for generic HTTP outputs and matching enabled UECP RDS outputs; streaming-server-specific delivery remains |
| Per-field metadata merge | Explicit source groups, per-field priorities, fallbacks, persistence/API/UI, preview, and live dispatch integrated; unavailable-source failover and overlapping-profile semantics need hardening |
| Data Rules | Persistence, API, dashboard create/edit/list/delete, sample-metadata preview, deterministic text transforms, minimum-duration filtering, asset-type allow-lists, Unicode-to-ASCII transliteration, custom find/replace substitutions, and live dispatch integrated; richer conditional logic and broader integration coverage remain |
| Input scheduling | Weekly recurrence, IANA time zones, overnight windows, included/excluded calendar-date exceptions, priority-based online failover, persistence/API/UI, and live metadata source selection implemented; broader integration tests remain |
| NextKast OnAir integration | Implemented as an authenticated HTTP GET/POST metadata receiver. Configure Broadcast Settings → HTTP Send Meta Data to send the generated HTTPS endpoint and NextKast metadata substitutions (@A artist, @T title, @L album, @D duration, @P type, @Y year, @C comments, @F cart number, @Q sequence; @S combined artist/title). Token is stored as a SHA-256 hash. Live NextKast interoperability verification remains outstanding. |
| RadioBOSS integration | Implemented as an authenticated HTTP notification receiver. Configure Settings → Options → Notifications to send artist, title, album, duration, genre, show name, and next-track variables to the generated endpoint. The RadioBOSS now-playing file export remains available through the generic file connector. |
| Myriad OCP integration | Implemented as a dedicated Myriad Playout Now Playing Billboard XML file connector. Enable “Write Now Playing to a Billboard file” in Station Settings → OCP, then map the XML element paths in Radio Metadata. Uses the documented local XML export and works without OCP Pro HTTP Push; XML field mapping is configurable because the exact file schema can vary. Live Myriad interoperability verification remains outstanding. |
| MegaSeg integration | Implemented as an authenticated HTTP GET/POST receiver for MegaSeg Send to Server. Configure Settings/Preferences → Logs → Send to Server with the generated HTTPS URL and the documented %Artist%, %Title%, %Album%, and %LengthSeconds% variables. Token is stored as a SHA-256 hash; live MegaSeg interoperability verification remains outstanding. The default NowPlaying.txt text export is not supported by this HTTP connector. |
| mAirList integration | Implemented as an authenticated HTTP logging receiver using mAirList logging variables. Configure the documented HTTP logging interface to POST track fields to the generated endpoint over HTTPS. Requires an mAirList edition/configuration that includes HTTP logging; live mAirList verification remains outstanding. |
| RadioDJ integration | Implemented using the official Now Playing Info plugin's local text-file export. Configure the plugin's File Export template as $artist$ - $title$ and grant the Radio Metadata service account read access to the exported file. This is not a direct RadioDJ database integration. |
| Generic vendor-specific automation adapters | Not implemented; connector framework and vendor protocol adapters remain a major next milestone |
| StationPlaylist integration | Implemented as a local XML-file connector; Studio must write its Now Playing XML file to a path readable by the Radio Metadata service account. This is not a proprietary direct API or FTP receiver. |
| Artwork library/cache | Station/global manual artwork rules, persistent positive/negative lookup cache, exact Unicode-normalized song matching, exact album-level fallback lookup, provider attribution, and forwarding through the existing output pipeline are implemented; additional providers, additional providers and configurable provider priority, per-station fallback overrides, and managed local image caching remain |
| Manual live overrides | Persistent per-station live overrides, enable/disable, expiry, clear/restore, and dispatch priority are implemented for the current HTTP output path; RDS encoder and streaming-server delivery remain |
| RT+ message builder/tagging | RT+ AID and title/artist character-position tagging preview implemented with API and unit tests; ODA group 3A identification, application-group bit encoding, and live RT+ encoder transmission remain |
| UECP encoder protocol | UECP frame encoding/decoding, CRC, escaping, and initial MEC builders have unit tests; verify MEC layouts against the applicable standard and test with physical encoders before claiming hardware support |
| Live RDS encoder dispatch | Initial station-bound UECP PS and dynamic RadioText delivery over TCP, UDP, and serial is implemented with sequence counters and delivery logs; PI/PTY/AF/TP/TA/MS/RT+, additional MEC groups, and physical encoder verification remain |
| Additional internet-radio providers and streaming-server outputs | Icecast and SHOUTcast DNAS metadata API outputs implemented; additional provider adapters and real-server interoperability testing remain |
| Authentication and role management | Not implemented |
| Database migrations and backup/restore | Incomplete |

## Delivery order

1. Stabilize current merge and Data Rules features with API tests, clear station
   grouping, editing, previews, and reliable live-dispatch behavior.
2. Harden Input Scheduling with API failure-path coverage and end-to-end
   verification of schedule transitions and source failover.
3. Complete manual and timed overrides separately for RDS/RBDS and internet metadata.
4. Harden the AzuraCast input and HTTP output paths with integration tests, retries,
   timeouts, duplicate suppression, and secret-safe logs.
5. Build RDS text/PS message builders and UECP framing with independent test vectors.
6. Add configurable encoder adapters, delivery status, capability handling, and
   an actual hardware compatibility test matrix.
7. Add documented playout/automation integrations, including StationPlaylist where
   its documented interface permits.
8. Expand artwork providers, managed local caching, and fallback policies.
9. Validate Icecast and SHOUTcast against real server versions, then expand internet-radio provider/output adapters and end-to-end tests.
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


## Reference input compatibility targets

The following list is preserved as a reference for the input and radio-automation
compatibility scope that Radio Metadata aims to evaluate and progressively
implement. It is based on the systems listed by MetaRadio. **This is a roadmap
reference, not a claim that Radio Metadata currently supports every listed
system.** Each connector must be implemented against a documented interface,
tested, and reflected accurately in the implementation-status table before it
is advertised as supported.

- ACRCloud
- Aeron Studio
- Arrakis Apex
- AudioVault
- AxelTech DJ Pro
- AzuraCast
- BreakawayCD
- BSI OpX
- Dalet 5.1e (Update 22)
- Dalet Galaxy
- DJB Automation
- ENCO DAD & ENCO PADapult
- Generic File, TCP and HTTP
- Genesys
- iAutomate
- Icecast Metadata Input
- iMediaTouch
- Jazler RadioStar 2 and Jazler SOHO
- Live365
- mAirList
- MegaSeg
- Myriad OCP
- NextKast OnAir
- NowPlaying2
- NPR Composer 2
- NPR PRSS MetaPub
- OmniPlayer
- OpenWeather
- OtsAV Radio
- PlayIt Live
- PlayoutONE Pro
- PlayoutONE Standard (free)
- ProppFrexx OnAir
- Radio.Cloud
- RadioBOSS
- RadioDJ
- RCS NexGen
- RCS Zetta
- Rivendell
- RSS Feed
- SAM Broadcaster
- Scott Studio SS32
- Simian Pro 2.3
- Smarts Broadcast Systems Skylla
- Spinitron
- StationPlaylist Studio
- Virtual DJ
- WestwoodOne Satellite
- WideOrbit Radio Automation
- Xdevel X-Automation
- ZaraRadio 1.6.2
- Zeno.FM
- Zenon Media

MetaRadio's published compatibility information also invites requests for
additional systems and points to generic templates for custom automation
integrations. Radio Metadata will pursue equivalent extensibility through
documented generic file, TCP, and HTTP interfaces where practical. Reference:
[MetaRadio input compatibility](https://mediarealm.com.au/contact/).
