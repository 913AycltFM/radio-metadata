# Radio Metadata

An independent, open-source radio metadata platform supporting **FM broadcast RDS/RBDS and internet radio metadata**. It receives now-playing information from playout, automation, and streaming systems; manages FM RDS data for compatible encoders; and distributes internet-radio metadata through supported streaming APIs and integrations. It does not generate FM audio or replace transmitter hardware.

**No licensing system:** no trials, license keys, activation, expiration, or license-based feature restrictions.

## Release status

**Development track: `1.0.0-alpha.2`**. This is a pre-release build, not the stable 1.0.0 release. See [the 1.0.0 release plan](docs/RELEASE_1.0.0.md) for required functionality, testing, and release gates.

## Product scope

Radio Metadata supports two distinct metadata delivery paths:

1. **FM broadcast RDS/RBDS:** manages station identity and RDS/RBDS profile data. The current alpha supports profile configuration, validation, and preview; live encoder transmission is not yet implemented.
2. **Internet radio:** manages now-playing metadata for online streams. The alpha includes configurable HTTP GET/POST, TCP/UDP, Icecast mount metadata, and SHOUTcast DNAS metadata outputs.

Playout and automation systems can provide metadata to either workflow. FM encoders and internet streaming servers use different protocols, so their output pipelines remain separate.

## Current capabilities

- FastAPI dashboard and JSON API.
- Configurable AzuraCast, OmniPlayer Now Playing XML, NPR PRSS MetaPub RadioDNS PI, legacy NPR Composer 2, HTTP/HTTPS JSON or XML, RSS/Atom, generic TCP JSON, and local JSON/XML-file inputs, stored persistently in SQLite.
- Dedicated PlayoutONE Pro MetaRadio TCP/XML push listener with configurable port and XML field mapping; see [PlayoutONE Pro integration](docs/PLAYOUTONE_PRO.md).
- Background polling, current now-playing metadata, DJ status, listener count, and next track.
- Automatic SQLite song-history capture when an observed track changes.
- Input enable/disable, edit, and delete controls.
- Test an AzuraCast connection from the input form before saving; the test does not create an input or add a song-history entry.
- Configurable HTTP GET/POST, TCP socket, UDP datagram, Icecast, and SHOUTcast DNAS output destinations, persisted in SQLite.
- Icecast metadata updates through `/admin/metadata` with HTTP authentication and a selected mountpoint.
- SHOUTcast metadata updates through `admin.cgi` with a selected stream ID; the DNAS API requires the admin password as a query parameter.
- Automatic output delivery on observed track changes and manual test sends.
- Persistent output delivery logs.
- Metadata placeholders for artist, title, album, artwork, station, duration, and observed time.
- Automatic missing-artwork lookup through the public iTunes Search API, with exact-match validation and persistent positive/negative caching; see [automatic artwork lookup](docs/AUTOMATIC_ARTWORK.md).
- Linux systemd installer and persistent database storage.
- RDS/RBDS profile CRUD, validation, and preview (not live transmission).
- Raw TCP, UDP, and optional serial byte-transport primitives (not complete encoder protocols).
- Generic timed metadata override prototype for the current HTTP output path.
- Initial metadata merge profiles, per-field source priorities, preview, and live dispatch integration.
- Data Rules with persistence, API, baseline dashboard create/list/delete, deterministic transformations/filters, and live dispatch application.
- Weekly Input Scheduling with IANA time zones, overnight windows, included/excluded calendar dates, priority ordering, online-source failover, and live metadata source selection.
- Terminal operation commands and a dashboard updater workflow.

These are alpha capabilities. See the release plan for the verification still required before 1.0.0.

## Requirements

- Ubuntu Server 24.04 or another modern Linux distribution.
- Python 3.12 recommended.
- Git.
- Network access to whichever metadata source you configure.

## Install on Linux

```bash
git clone https://github.com/913AycltFM/radio-metadata.git
cd radio-metadata
sudo bash install.sh
```

The installer creates the `radiometa` service account, Python virtual environment, systemd service, and persistent database directory at `/var/lib/radio-metadata`.

The installer configures Nginx to serve the dashboard at `http://SERVER-IP` on standard port **80**. The FastAPI/Uvicorn process listens only on `127.0.0.1` at its internal application port; users do not need to enter `:8000`.

### Optional free HTTPS (Let's Encrypt)

Nginx is installed and configured automatically as the public reverse proxy on port **80**. To enable port **443** with a free Let's Encrypt certificate, during an interactive install answer **yes** when asked to configure HTTPS, then enter a public DNS name (for example, `metadata.example.com`) and an email address.

For an unattended install, provide the domain and email as environment variables:

```bash
sudo env RADIO_METADATA_DOMAIN=metadata.example.com LETSENCRYPT_EMAIL=admin@example.com bash install.sh
```

The domain must already resolve to this server, and inbound TCP ports **80 and 443** must be reachable. The installer configures Uvicorn to listen only on localhost behind Nginx, obtains the certificate, redirects HTTP to HTTPS, enables Certbot's renewal timer, and reloads Nginx after certificate renewal. If certificate issuance fails, check DNS/firewall settings and retry:

```bash
sudo certbot --nginx -d metadata.example.com
```

HTTPS requires a public DNS domain name; do not enter a bare IP address. If HTTPS is not enabled, the dashboard remains available over HTTP on port 80. Uvicorn remains bound to localhost behind Nginx in either case. Radio Metadata includes a one-time administrator setup flow and private administrator sign-in for the dashboard and management API. HTTPS encrypts the connection in transit; use it whenever credentials or station configuration cross an untrusted network. Configured incoming webhook routes are integration endpoints and should be protected by network controls or an authenticated reverse proxy when exposed beyond a trusted network.

## Configure

The first-run configuration is station-neutral; no station is preconfigured. Add a supported input in the dashboard. Available polling connectors include AzuraCast, OtsAV Radio CSV/TXT play logs, PlayIt Live Now Playing text files, PlayoutONE Standard Monitor Text File outputs, ProppFrexx OnAir event-driven text-file exports, OpenWeather current conditions, OmniPlayer Now Playing XML files, NPR PRSS MetaPub National RadioDNS PI feeds, legacy NPR Composer 2 widget APIs (while existing station widgets remain accessible), StationPlaylist Studio XML files, optional ACRCloud music recognition from live audio streams, HTTP/HTTPS JSON or XML APIs, RSS/Atom feeds, newline-delimited JSON over TCP, and local JSON or XML files. ACRCloud requires an ACRCloud project and FFmpeg on the server; see [ACRCloud setup](docs/ACRCLOUD.md). HTTP and file XML inputs support configurable, namespace-tolerant element paths. PlayoutONE Standard is supported separately through PlayoutONE Monitor's Text File output using the documented Standard-compatible Artist, Title, Album, and AirtimeUTC tags (see [PlayoutONE Standard setup](docs/PLAYOUTONE_STANDARD.md)). ProppFrexx OnAir is supported through its documented Streaming.OnSongTitleChange event and EXEC_WRITE_FILE command using track macros (see [ProppFrexx OnAir setup](docs/PROPPFREXX_ONAIR.md)). PlayoutONE Pro is supported as a separate TCP/XML push input; configure the MetaRadio output in PlayoutONE Monitor and map the XML fields in Radio Metadata (see [PlayoutONE Pro setup](docs/PLAYOUTONE_PRO.md)). The StationPlaylist Studio connector reads a local XML file generated by Studio; see [StationPlaylist Studio integration](docs/STATIONPLAYLIST_STUDIO.md). The OmniPlayer connector reads the Now Playing XML file generated by OmniPlayer and uses configurable XML element paths to map fields; see [OmniPlayer integration](docs/OMNIPLAYER.md). The OpenWeather connector polls current conditions by configured coordinates and maps weather, temperature, location, humidity, wind, and condition artwork into station metadata; see [OpenWeather integration](docs/OPENWEATHER.md). The PlayIt Live connector reads the built-in Tools → Now Playing Text File target using documented placeholders; see [PlayIt Live integration](docs/PLAYIT_LIVE.md). The OtsAV connector reads the latest entry from the daily OtsAV Play Log in CSV or TXT format. CSV columns are configurable by header name or zero-based index, and TXT lines use a configurable named-group regular expression because OtsAV's public documentation does not define a universal row schema; see [OtsAV Radio integration](docs/OTSAV_RADIO.md). The NPR Composer 2 connector reads the legacy public widget API using a station UCS/widget ID; Composer 2 has been retired in favor of Cadence, so existing widget access must be confirmed. See [NPR Composer 2 integration](docs/NPR_COMPOSER_2.md). The NPR PRSS MetaPub connector reads the National RadioDNS Program Information (PI) XML feed from ContentDepot. It requires an NPR-issued RadioDNS PI API client ID, the FQDN and service ID listed in the Service Information (SI) document, and the station's timezone; see [NPR PRSS MetaPub integration](docs/NPR_PRSS_METAPUB.md). Configure HTTP, TCP/UDP, Icecast, or SHOUTcast destinations for the internet-metadata output path. Icecast requires an absolute server base URL, mountpoint, and credentials. SHOUTcast requires the DNAS base URL, stream ID, and admin password. Use HTTPS when available; SHOUTcast DNAS authentication places its password in the request query string, which may be recorded by server/proxy logs. Icecast metadata updates are subject to Icecast mount and codec support. RDS/RBDS profiles can be configured and previewed, but live encoder control is not yet available.

## API

- `GET /api/health` — application health and version.
- `GET /api/inputs` — list configured inputs.
- `POST /api/inputs` — add an AzuraCast, StationPlaylist Studio XML, HTTP/HTTPS JSON or XML, RSS/Atom, generic TCP JSON, local JSON/XML-file, or webhook input.
- `POST /api/inputs/test` — test a polling input without saving it.
- `PUT /api/inputs/{input_id}` — update an input.
- `DELETE /api/inputs/{input_id}` — delete an input.
- `GET /api/input-schedules` — list weekly input schedules.
- `POST /api/input-schedules` — create an input schedule.
- `PUT /api/input-schedules/{schedule_id}` — update an input schedule.
- `DELETE /api/input-schedules/{schedule_id}` — delete an input schedule.
- `GET /api/input-schedules/resolve/{station_id}` — preview the currently selected source and failover candidates.
- `GET /api/messages` — list scheduled station messages.
- `POST /api/messages` — create a scheduled metadata message.
- `PUT /api/messages/{message_id}` — update a scheduled message.
- `DELETE /api/messages/{message_id}` — remove a scheduled message.
- `GET /api/outputs` — list configured HTTP, TCP, UDP, Icecast, and SHOUTcast destinations (passwords are never returned).
- `POST /api/outputs` — add an HTTP, TCP, UDP, Icecast, or SHOUTcast destination.
- `PUT /api/outputs/{output_id}` — update a destination.
- `DELETE /api/outputs/{output_id}` — delete a destination.
- `POST /api/outputs/{output_id}/test` — send a test using current metadata or sample data.
- `GET /api/stations` — latest station metadata and connection status.
- `GET /api/logs` — recent output delivery attempts, filterable by output ID.
- `GET /api/history` — recent song history.

The API is evolving during alpha. Consult the source and release notes for the current schemas.

## Scheduled messages

The current Message Scheduler is an alpha prototype for timed metadata overrides on the HTTP output path. It is not audio playout scheduling and is not yet a complete RDS RadioText/PS or streaming-server scheduling implementation.

## Metadata outputs

Open **Outputs** in the dashboard to add a destination. HTTP supports GET or POST; TCP writes one UTF-8 payload per connection; UDP sends one UTF-8 datagram. Icecast uses `/admin/metadata` with `mount`, `mode=updinfo`, and `song`, authenticated with HTTP Basic authentication; Radio Metadata parses the Icecast response and requires a positive metadata-update confirmation rather than treating every HTTP 200 as success. SHOUTcast uses `/admin.cgi?sid=...&mode=updinfo&song=...&pass=...`. Both server outputs retry transient connection failures and HTTP 429/5xx responses up to three attempts, while authentication/client errors are not retried. Keep server URLs and credentials private; SHOUTcast DNAS requires its password in the query string, so prefer HTTPS and review proxy/server access-log policies. Icecast metadata updating is mount-specific and is only supported by Icecast for legacy ICY codecs such as MP3 and AAC; Vorbis/Opus and other codecs may not accept this update method. Enabled destinations receive metadata automatically when the background poller observes a track change. Use **Send test** to send the current online track (or a sample payload if no station is online). TCP delivery confirms that the local socket write completed; UDP delivery confirms that the datagram was handed to the operating system, not that the receiver processed it.

Available template placeholders:

- `{artist}`, `{title}`, `{album}`
- `{artwork_url}`, `{station}`, `{duration}`, `{played_at}`

For HTTP GET requests, placeholders in the URL are URL-encoded. HTTP POST, TCP, and UDP support JSON, plain text, and form URL-encoded payload templates. JSON placeholders are escaped. Only configure destinations you trust; network outputs may point to private LAN services.

## Terminal commands

Run these commands from the repository directory:

```bash
./install
./update
./status
./restart
./logs
./version
./uninstall
```

- `./install` installs or refreshes the Linux service.
- `./update` updates the application using the installed updater helper.
- `./status` displays systemd service status.
- `./restart` restarts the service.
- `./logs` follows the service journal.
- `./version` displays the installed commit and application version.
- `./uninstall` removes the application but preserves the database and saved environment. `./uninstall --purge` explicitly deletes persistent data too.

The commands use `/opt/radio-metadata` for the installed application and `/var/lib/radio-metadata` for persistent data.

## Updating from the dashboard

Open **Settings → Application updates**, check for a newer commit, then select **Update now**. Existing installations must run the current installer once to install the restricted updater helper.

## Service operations

```bash
sudo systemctl status radio-metadata
sudo journalctl -u radio-metadata -f
sudo systemctl restart radio-metadata
```

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
python -m unittest discover -s tests -v
```

The SQLite database defaults to `data/radio-metadata.sqlite3` for development. Set `RADIO_METADATA_DB` to change its location.

## Documentation

- [1.0.0 Release Plan](docs/RELEASE_1.0.0.md)
- [Feature-parity implementation roadmap](docs/FEATURE_PARITY_ROADMAP.md)
- [RDS/RBDS support status](docs/RDS_RBDS_SUPPORT.md)
- [HTTP webhook input integration](docs/WEBHOOK_INPUTS.md)
- [Input Scheduling and date exceptions](docs/INPUT_SCHEDULING.md)

## Security

The dashboard and management API require the private administrator session created during one-time first-run setup. There is no public registration or general user-account system. Use HTTPS for remote access, restrict network exposure with firewall or reverse-proxy controls, and protect configured incoming webhook endpoints separately because they are integration routes rather than administrator-login pages. Keep credentials and destination URLs private.


## Sign-in and first-run setup

On first launch, open the application URL. Radio MetaData displays a one-time administrator setup page. Create the administrator username and a strong password (at least 12 characters). After setup, the dashboard and management API require a signed-in administrator session. Sessions use an HTTP-only, SameSite cookie and expire after 12 hours. Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes. Incoming webhook endpoints remain accessible for configured integrations. Serve the application over HTTPS in production. The automated test workflow sets `RADIO_METADATA_TESTING=1` to exercise API tests without interactive sign-in; do not set this variable on a production server.


## Managing HTTPS from Settings

On Ubuntu/Debian installations, the **Settings → Let's Encrypt SSL** panel can request a free TLS certificate after the latest installer has been run. Enter the public domain name and a valid email address. The installer installs a root-owned HTTPS helper and grants the application account permission to run only that helper; the dashboard does not receive unrestricted root access.

Before enabling HTTPS:
- Create an A/AAAA DNS record pointing the chosen domain to this server.
- Allow inbound TCP ports 80 and 443 through the server firewall and cloud firewall.
- If a DNS proxy is enabled (for example, Cloudflare), temporarily use DNS-only mode while Let's Encrypt performs HTTP validation.
- The feature currently supports Ubuntu/Debian systems using apt, Nginx, and Certbot.

Certificate renewal is handled by the Certbot systemd timer. The Settings panel verifies the certificate and domain, displays expiry and renewal-timer status, and can configure or renew the certificate. Enabling HTTPS changes the app listener to localhost behind Nginx. The Nginx site is dedicated to Radio Metadata and removes any separate Nginx Basic Authentication prompt; the application's own private administrator login remains in place. Do not run the setup against a domain already serving another website on the same Nginx virtual host.
