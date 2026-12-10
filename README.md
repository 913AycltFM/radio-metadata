# Radio Metadata

An independent, open-source radio metadata platform supporting **FM broadcast RDS/RBDS and internet radio metadata**. It receives now-playing information from playout, automation, and streaming systems; manages FM RDS data for compatible encoders; and distributes internet-radio metadata through supported streaming APIs and integrations. It does not generate FM audio or replace transmitter hardware.

**No licensing system:** no trials, license keys, activation, expiration, or license-based feature restrictions.

## Release status

**Development track: `1.0.0-alpha.2`**. This is a pre-release build, not the stable 1.0.0 release. See [the 1.0.0 release plan](docs/RELEASE_1.0.0.md) for required functionality, testing, and release gates.

## Product scope\n\nRadio Metadata supports two distinct metadata delivery paths:\n\n1. **FM broadcast RDS/RBDS:** RDS is the European system and RBDS is its North American variant. The application manages station identity, Program Service, Program Type, RadioText, RT+, Alternative Frequencies, traffic flags, schedules, and communication with compatible FM RDS encoders.\n2. **Internet radio:** the application manages now-playing information such as artist, title, album, artwork, station name, and related metadata for online streams through supported streaming-server APIs and integrations. This is streaming metadata, not an RDS signal.\n\nPlayout and automation systems can provide metadata to either workflow. The two output paths remain distinct because FM encoders and internet streaming servers use different protocols. The alpha.2 Message Scheduler is currently a generic metadata override prototype and will be expanded to support the appropriate fields and delivery behavior in both workflows.\n\n## Current capabilities

- FastAPI dashboard and JSON API.
- Configurable AzuraCast inputs, stored persistently in SQLite.
- Background polling continues even when the dashboard is closed.
- Current now-playing metadata, live DJ status, listener count, and next track.
- Automatic SQLite song-history capture when an observed track changes.
- Input enable/disable, edit, and delete controls.
- Configurable HTTP GET and POST output destinations, persisted in SQLite.
- Automatic output delivery when a new track is observed, plus manual test sends.
- Persistent output delivery logs with HTTP status, result, destination, and track details.
- Metadata placeholders for artist, title, album, artwork, station, duration, and observed time.
- JSON-safe template rendering and URL-encoded GET placeholders.
- Linux systemd installer and persistent database storage.
- Configurable RDS/RBDS profiles with creation, editing, validation, and preview (encoder transmission is not yet connected).
- Alpha.2 scheduled metadata override prototype; RDS-specific scheduling and full internet-stream metadata scheduling still need completion.
- Foundational TCP, UDP, and optional RS-232/USB serial byte transports for future encoder adapters; these are not yet connected to live RDS transmission.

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

Open `http://SERVER-IP:8000` in a browser.

## Configure

The current alpha input screen supports AzuraCast as an internet-radio metadata source. The FM workflow is to connect supported playout/automation software, configure each station's RDS/RBDS profile, then configure a compatible RDS encoder. Internet-radio workflows use their own streaming-server integrations. No station is preconfigured.

## API

- `GET /api/health` — application health and version.
- `GET /api/inputs` — list configured inputs.
- `POST /api/inputs` — add an AzuraCast input.
- `PUT /api/inputs/{input_id}` — update an input.
- `DELETE /api/inputs/{input_id}` — delete an input.
- `GET /api/messages` — list scheduled station messages.
- `POST /api/messages` — create a scheduled metadata message.
- `PUT /api/messages/{message_id}` — update a scheduled message.
- `DELETE /api/messages/{message_id}` — remove a scheduled message.
- `GET /api/outputs` — list configured HTTP destinations.
- `POST /api/outputs` — add an HTTP GET or POST destination.
- `PUT /api/outputs/{output_id}` — update a destination.
- `DELETE /api/outputs/{output_id}` — delete a destination.
- `POST /api/outputs/{output_id}/test` — send a test using current metadata or sample data.
- `GET /api/stations` — latest station metadata and connection status.
- `GET /api/logs` — recent output delivery attempts, filterable by output ID.
- `GET /api/history` — most recent 50 history entries.
- `GET /api/history?limit=100` — up to 500 entries.
- `GET /api/history?station_id=main` — history for one input ID.

Example input creation:

```json
{
  "name": "91.3 Ayclt FM",
  "input_type": "azuracast",
  "base_url": "https://radio.913aycltfm.com",
  "station_shortcode": "91.3_ayclt_fm",
  "enabled": true,
  "poll_interval_seconds": 15
}
```

The history timestamp is the time Radio Metadata first observed a track, not a playout-system-reported start time.


### Scheduled messages\n\nOpen **Message Scheduler** to create a timed now-playing override. Choose one configured station or **All stations**, enter the replacement artist/title and optional album/artwork, then choose start and end times. The browser converts the selected local times to UTC before saving. The scheduler automatically applies the message to enabled HTTP outputs while the time window is active, then returns to the station's live metadata when it ends. Station-specific messages take precedence over an all-stations message.\n\n## HTTP outputs

Open **Outputs** in the dashboard to add a destination. Choose GET or POST, enter an HTTP/HTTPS URL, and enable it. Enabled destinations receive metadata automatically when the background poller observes a track change. Use **Send test** to send the current online track (or a sample payload if no station is online).

Available template placeholders:

- `{artist}`, `{title}`, `{album}`
- `{artwork_url}`, `{station}`, `{duration}`, `{played_at}`

For GET requests, placeholders in the URL are URL-encoded. POST supports JSON, plain text, and form URL-encoded content types. The default JSON body is:

```json
{"artist":"{artist}","title":"{title}","album":"{album}","artwork_url":"{artwork_url}","station":"{station}","duration":{duration},"played_at":"{played_at}"}
```

Only configure destinations you trust. Output URLs can point to private LAN services, which supports local radio automation and station systems.

## Terminal commands

After cloning the repository, run these commands from its directory:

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
- `./update` downloads the latest `main` branch, installs dependencies, and restarts the service.
- `./status` displays systemd service status.
- `./restart` restarts the service.
- `./logs` follows the service journal.
- `./version` displays the installed commit and application version.
- `./uninstall` removes the application but preserves the database and saved environment. `./uninstall --purge` explicitly deletes persistent data too.

The commands use `/opt/radio-metadata` for the installed application and `/var/lib/radio-metadata` for persistent data. The installer restores a previously saved environment file after an uninstall.

## Updating from the dashboard

Open **Settings → Application updates**, check for a newer commit, then select **Update now**. The service briefly restarts. Station settings, RDS profiles, and song history are stored separately and preserved. Existing installations must run the current installer once to install the restricted updater helper.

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
```

The SQLite database defaults to `data/radio-metadata.sqlite3` for development. Set `RADIO_METADATA_DB` to change its location.

Run tests:

```bash
python -m unittest discover -s tests -v
```

## Feature-parity roadmap

See [the complete MetaRadio-style feature-parity implementation plan](docs/FEATURE_PARITY_ROADMAP.md) for the full scope, current implementation status, and delivery order. The first independently tested metadata merge engine is present, but it is not yet wired into station configuration, dashboard controls, or live dispatch.

## Roadmap

Next modules include UECP frame encoding and RDS message builders, live encoder configuration and dispatch, capability discovery, StationPlaylist integration, metadata merge and source priority, data transformations, input scheduling, artwork management, and live overrides. Current RDS/RBDS status and the implementation plan are documented in [docs/RDS_RBDS_SUPPORT.md](docs/RDS_RBDS_SUPPORT.md).

## Security

The dashboard and configuration API do not yet include user authentication. Do not expose the dashboard directly to the public internet. Keep it on a trusted LAN until authentication and HTTPS are implemented through a trusted reverse proxy or access gateway.
