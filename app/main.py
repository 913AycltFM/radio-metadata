from __future__ import annotations

import asyncio
import os
import re
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, HttpUrl

from app.database import (
    delete_input, get_song_history, initialize_database, list_inputs,
    record_now_playing, save_input, seed_inputs,
)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASE_URL = os.getenv("AZURACAST_BASE_URL", "https://radio.913aycltfm.com").rstrip("/")
DEFAULT_STATIONS = [
    {"id": "main", "name": "91.3 Ayclt FM", "station_shortcode": os.getenv("STATION_MAIN", "91.3_ayclt_fm")},
    {"id": "hd2", "name": "91.3 Ayclt FM HD2", "station_shortcode": os.getenv("STATION_HD2", "91.3_ayclt_fm_hd2")},
    {"id": "hd3", "name": "91.3 Ayclt FM HD3", "station_shortcode": os.getenv("STATION_HD3", "91.3_ayclt_fm_hd3")},
    {"id": "hd4", "name": "91.3 Ayclt FM HD4", "station_shortcode": os.getenv("STATION_HD4", "91.3_ayclt_fm_hd4")},
]
POLL_INTERVAL = max(5, min(int(os.getenv("POLL_INTERVAL_SECONDS", "15")), 300))
poll_task: asyncio.Task | None = None
poll_lock = asyncio.Lock()
latest_stations: list[dict[str, Any]] = []
last_polled: dict[str, float] = {}


class InputCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    input_type: Literal["azuracast"] = "azuracast"
    base_url: HttpUrl
    station_shortcode: str = Field(min_length=1, max_length=120)
    enabled: bool = True
    poll_interval_seconds: int = Field(default=15, ge=5, le=300)


class InputUpdate(InputCreate):
    pass


def input_payload(item: InputCreate, input_id: str | None = None) -> dict[str, Any]:
    safe_id = input_id or re.sub(r"[^a-z0-9]+", "-", item.name.lower()).strip("-") or str(uuid4())
    return {
        "id": safe_id,
        "name": item.name.strip(),
        "input_type": item.input_type,
        "base_url": str(item.base_url).rstrip("/"),
        "station_shortcode": item.station_shortcode.strip(),
        "enabled": item.enabled,
        "poll_interval_seconds": item.poll_interval_seconds,
    }


async def read_station(client: httpx.AsyncClient, source: dict[str, Any]) -> dict[str, Any]:
    endpoint = f"{source['base_url'].rstrip('/')}/api/nowplaying/{source['station_shortcode']}"
    result: dict[str, Any] = {
        "id": source["id"], "name": source["name"],
        "shortcode": source["station_shortcode"], "input_type": source["input_type"],
        "online": False,
    }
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
        if result["online"]:
            record_now_playing(result, result["received_at"])
    except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
        result["error"] = str(exc)
    return result


async def poll_sources(due_only: bool = False) -> list[dict[str, Any]]:
    global latest_stations, last_polled
    async with poll_lock:
        sources = [item for item in list_inputs() if item["enabled"]]
        active_ids = {item["id"] for item in sources}
        latest_by_id = {item["id"]: item for item in latest_stations if item["id"] in active_ids}
        now = asyncio.get_running_loop().time()
        if due_only:
            sources_to_read = [item for item in sources if now - last_polled.get(item["id"], 0) >= item["poll_interval_seconds"]]
        else:
            sources_to_read = sources
        if sources_to_read:
            timeout = httpx.Timeout(8.0, connect=4.0)
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                values = await asyncio.gather(*(read_station(client, item) for item in sources_to_read))
            for item, value in zip(sources_to_read, values):
                latest_by_id[item["id"]] = value
                last_polled[item["id"]] = now
        latest_stations = [latest_by_id[item["id"]] for item in sources if item["id"] in latest_by_id]
        return latest_stations


async def poll_once() -> list[dict[str, Any]]:
    return await poll_sources(due_only=False)


async def polling_loop() -> None:
    while True:
        try:
            await poll_sources(due_only=True)
        except asyncio.CancelledError:
            raise
        except Exception:
            # Keep the service alive; a later cycle retries failed polling.
            pass
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(_: FastAPI):
    global poll_task
    initialize_database()
    seed_inputs([
        {
            "id": item["id"], "name": item["name"], "input_type": "azuracast",
            "base_url": DEFAULT_BASE_URL, "station_shortcode": item["station_shortcode"],
            "poll_interval_seconds": POLL_INTERVAL,
        }
        for item in DEFAULT_STATIONS
    ])
    poll_task = asyncio.create_task(polling_loop(), name="radio-metadata-poller")
    yield
    if poll_task:
        poll_task.cancel()
        with suppress(asyncio.CancelledError):
            await poll_task


app = FastAPI(
    title="Radio Metadata",
    description="Radio metadata management and integration API.",
    version="0.3.0",
    lifespan=lifespan,
)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "application": "radio-metadata", "version": app.version}


@app.get("/api/inputs")
async def inputs() -> dict[str, Any]:
    items = list_inputs()
    return {"count": len(items), "inputs": items}


@app.post("/api/inputs", status_code=201)
async def create_input(item: InputCreate) -> dict[str, Any]:
    payload = input_payload(item)
    if any(existing["id"] == payload["id"] for existing in list_inputs()):
        payload["id"] = f"{payload['id']}-{uuid4().hex[:6]}"
    return {"input": save_input(payload)}


@app.put("/api/inputs/{input_id}")
async def update_input(input_id: str, item: InputUpdate) -> dict[str, Any]:
    from app.database import get_input
    if not get_input(input_id):
        raise HTTPException(status_code=404, detail="Input not found")
    return {"input": save_input(input_payload(item, input_id))}


@app.delete("/api/inputs/{input_id}", status_code=204)
async def remove_input(input_id: str) -> Response:
    if not delete_input(input_id):
        raise HTTPException(status_code=404, detail="Input not found")
    return Response(status_code=204)


@app.get("/api/stations")
async def get_stations(refresh: bool = False) -> dict[str, Any]:
    values = await poll_once() if refresh or not latest_stations else latest_stations
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "station_count": len(values),
        "stations": values,
    }


@app.get("/api/history")
async def history(
    limit: int = Query(default=50, ge=1, le=500),
    station_id: str | None = Query(default=None, max_length=120),
) -> dict[str, Any]:
    entries = get_song_history(limit=limit, station_id=station_id)
    return {"count": len(entries), "history": entries}


@app.get("/")
async def dashboard() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
