# Radio Metadata

An independent, open-source radio metadata platform for Linux radio stations. It is designed to connect playout and streaming systems, normalize now-playing data, and distribute metadata to configured destinations.

**No licensing system:** no trials, license keys, activation, expiration, or license-based feature restrictions.

## Current capabilities

- FastAPI dashboard and JSON API.
- AzuraCast now-playing monitoring for the four 91.3 Ayclt FM services.
- Automatic SQLite song-history capture when a station's observed track changes.
- History API with station filtering and bounded result limits.
- Linux systemd installer and persistent database storage.

## Requirements

- Ubuntu Server 24.04 or another modern Linux distribution.
- Python 3.12 recommended.
- Git.
- Network access to the AzuraCast server.

## Install on Linux

```bash
git clone https://github.com/913AycltFM/radio-metadata.git
cd radio-metadata
sudo bash install.sh
```

The installer creates the `radiometa` service account, Python virtual environment, systemd service, and persistent database directory at `/var/lib/radio-metadata`.

Open `http://SERVER-IP:8000` in a browser.

## Configure

Edit `/opt/radio-metadata/.env`:

```dotenv
AZURACAST_BASE_URL=https://radio.913aycltfm.com
STATION_MAIN=91.3_ayclt_fm
STATION_HD2=91.3_ayclt_fm_hd2
STATION_HD3=91.3_ayclt_fm_hd3
STATION_HD4=91.3_ayclt_fm_hd4
APP_HOST=0.0.0.0
APP_PORT=8000
RADIO_METADATA_DB=/var/lib/radio-metadata/radio-metadata.sqlite3
```

After changing settings:

```bash
sudo systemctl restart radio-metadata
```

## API

- `GET /api/health` — application health and version.
- `GET /api/stations` — current station metadata and connection status. Polling this endpoint also records newly observed tracks.
- `GET /api/history` — most recent 50 history entries.
- `GET /api/history?limit=100` — up to 500 entries.
- `GET /api/history?station_id=main` — history for one station (`main`, `hd2`, `hd3`, or `hd4`).

The history timestamp is the time Radio Metadata first observed a track, not a playout-system-reported start time.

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

## Roadmap

Planned modules include configurable inputs and outputs, StationPlaylist integration, metadata merge rules, data transformations, message and input scheduling, artwork management, live overrides, RadioText+, and delivery logs.

## Security

Do not expose the dashboard directly to the public internet without adding authentication and HTTPS through a trusted reverse proxy or access gateway.
