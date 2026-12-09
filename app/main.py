from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

ROOT = Path(__file__).resolve().parent.parent
AZURACAST_BASE_URL = os.getenv("AZURACAST_BASE_URL", "https://radio.913aycltfm.com").rstrip("/")
STATIONS = [
    {"id": "main", "name": "91.3 Ayclt FM", "shortcode": os.getenv("STATION_MAIN", "91.3_ayclt_fm")},
    {"id": "hd2", "name": "91.3 Ayclt FM HD2", "shortcode": os.getenv("STATION_HD2", "91.3_ayclt_fm_hd2")},
    {"id": "hd3", "name": "91.3 Ayclt FM HD3", "shortcode": os.getenv("STATION_HD3", "91.3_ayclt_fm_hd3")},
    {"id": "hd4", "name": "91.3 Ayclt FM HD4", "shortcode": os.getenv("STATION_HD4", "91.3_ayclt_fm_hd4")},
]

app = FastAPI(title="Radio Metadata", description="Radio metadata management and integration API.", version="0.1.0")


async def read_station(client: httpx.AsyncClient, station: dict[str, str]) -> dict[str, Any]:
    endpoint = f"{AZURACAST_BASE_URL}/api/nowplaying/{station['shortcode']}"
    result: dict[str, Any] = {"id": station["id"], "name": station["name"], "shortcode": station["shortcode"], "online": False}
    try:
        response = await client.get(endpoint)
        response.raise_for_status()
        data = response.json()
        current = data.get("now_playing") or {}
        song = current.get("song") or {}
        live = data.get("live") or {}
        listeners = data.get("listeners") or {}
        upcoming = (data.get("playing_next") or {}).get("song") or {}
        result.update({
            "online": bool(data.get("is_online", True)),
            "title": song.get("title") or "Unknown title",
            "artist": song.get("artist") or "Unknown artist",
            "album": song.get("album") or "",
            "art": song.get("art") or "",
            "duration": song.get("duration"),
            "elapsed": current.get("elapsed"),
            "remaining": current.get("remaining"),
            "next_title": upcoming.get("title"),
            "is_live": bool(live.get("is_live")),
            "dj": live.get("streamer_name") if live.get("is_live") else None,
            "listeners": listeners.get("current"),
            "received_at": datetime.now(timezone.utc).isoformat(),
        })
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        result["error"] = str(exc)
    return result


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "application": "radio-metadata"}


@app.get("/api/stations")
async def get_stations() -> dict[str, Any]:
    timeout = httpx.Timeout(8.0, connect=4.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        values = await asyncio.gather(*(read_station(client, station) for station in STATIONS))
    return {"generated_at": datetime.now(timezone.utc).isoformat(), "station_count": len(values), "stations": values}


@app.get("/")
async def dashboard() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
