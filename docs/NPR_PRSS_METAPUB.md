# NPR PRSS MetaPub input

Radio Metadata's NPR PRSS MetaPub connector reads the **National RadioDNS Program Information (PI)** XML feed published through NPR ContentDepot. It is a read-only polling input; it does not upload metadata to NPR or change ContentDepot schedules.

## NPR access requirements

The National PI endpoint requires the RadioDNS PI API client ID issued by NPR Distribution. The connector sends that value in the `x-radiodnsspi-api-key` HTTP header. It is not an NPR Composer UCS ID, a Cadence credential, or a ContentDepot OAuth bearer token.

Contact NPR Distribution / PRSS Help Desk to request the client ID and confirm your station's access to National MetaPub PI documents. The public MetaPub service overview describes how NPR distributes program, story, artist, image, and album-art metadata to stations. See [NPR MetaPub](https://www.nprdistribution.org/metapub).

## Find the FQDN and service ID

1. Open the National Service Information (SI) document at `https://contentdepot.prss.org/radiodns/spi/3.1/SI.xml`.
2. Locate the `radiodns` element and copy its `fqdn` value.
3. Locate the National MetaPub service that you need. The published National SI currently defines the service IDs `streams` and `files`; choose the service matching the programming you receive.
4. Do not guess the FQDN or substitute a station call sign. Use the values published in the SI document.

The National Program Information endpoint follows this pattern:

`https://contentdepot.prss.org/radiodns/spi/3.1/id/{fqdn}/{service-id}/{yyyymmdd}_PI.xml`

The PI document contains a 24-hour schedule. NPR's specification recommends using HTTP cache headers and ETags for efficient refresh; the current connector polls the configured PI document at the Radio Metadata input interval.

## Configure the input

1. Open **Input Systems** and add a new input.
2. Select **NPR PRSS MetaPub (RadioDNS PI · polling)**.
3. Enter a descriptive input name.
4. Set the ContentDepot host to `https://contentdepot.prss.org`.
5. Enter the SI document's FQDN.
6. Select the service ID (`streams` or `files`).
7. Enter the destination station ID used by your Radio Metadata outputs (for example, `main_fm`).
8. Enter the NPR-issued RadioDNS PI API client ID.
9. Set the timezone used by the station's schedule (for example, `America/Chicago`).
10. Choose a poll interval from 1 to 300 seconds.
11. Select **Test connection**, then save the input if the test returns current program metadata.

The API client ID is stored in the private input configuration and is not returned in the public input listing. When editing an existing input, leave the API client ID blank to keep the saved value.

## How metadata is selected

Radio Metadata retrieves the PI XML for the current calendar date in the configured timezone. It selects the programme whose absolute start time and duration contain the current time. When a current `programmeEvent` (a story or piece) is active, its title, contributor, description, image, and duration are used. Otherwise the programme title and programme-level details are used. The next scheduled programme event is exposed as `next_title` when present.

The PI format uses RadioDNS SPI XML. Programme events can contain relative start times and durations within their parent programme. The connector resolves those offsets against the programme start time.

Use **Input Scheduling** in Radio Metadata to select this MetaPub source during the times your station actually carries the corresponding NPR/PRSS syndicated programming. The National PI guide describes PRSS programming, not your station's complete local automation schedule. Keep your local automation source active for locally originated programming and configure source priorities/failover as needed.

## Limitations and verification

- The connector reads National PI documents only. It does not implement station-specific PI discovery, the NPR ContentDepot management API, OAuth, the deprecated MetaPub ingest API, or NPR Cadence.
- NPR must issue the API client ID; Radio Metadata cannot generate or bypass NPR access.
- NPR documents national service IDs and API-key requirements in the ContentDepot OpenAPI specification. Station access and current feed availability must be confirmed with NPR.
- Automated tests validate PI parsing, time-window selection, metadata extraction, API-key header use, configuration, and error handling. They do not prove live NPR account access or vendor interoperability.
- MetaPub provides descriptive broadcast metadata. This connector does not transmit audio or RF.

## Technical references

- [NPR Distribution — MetaPub](https://www.nprdistribution.org/metapub)
- [ContentDepot API — RadioDNS endpoints](https://contentdepot.prss.org/api/swagger-v2.yaml)
- [ContentDepot RadioDNS Service Information](https://contentdepot.prss.org/radiodns/spi/3.1/SI.xml)
- [RadioDNS Service and Programme Information specification](https://radiodns.org/technical/documentation/)
- [ETSI TS 102 818 v3.4.1](https://www.etsi.org/deliver/etsi_ts/102800_102899/102818/03.04.01_60/ts_102818v030401p.pdf)
