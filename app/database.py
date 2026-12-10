from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent.parent


def database_path() -> Path:
    configured = os.getenv("RADIO_METADATA_DB", "").strip()
    return Path(configured).expanduser() if configured else ROOT / "data" / "radio-metadata.sqlite3"


def connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


@contextmanager
def db_connection() -> Iterator[sqlite3.Connection]:
    connection = connect()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database() -> None:
    with db_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS song_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                station_id TEXT NOT NULL,
                station_name TEXT NOT NULL,
                shortcode TEXT NOT NULL,
                artist TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL DEFAULT '',
                album TEXT NOT NULL DEFAULT '',
                artwork_url TEXT NOT NULL DEFAULT '',
                recorded_at TEXT NOT NULL
            )
        """)
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_song_history_station_recorded "
            "ON song_history(station_id, recorded_at DESC)"
        )


def record_now_playing(station: dict[str, Any], recorded_at: str) -> bool:
    artist = str(station.get("artist") or "").strip()
    title = str(station.get("title") or "").strip()
    if not title or title == "Unknown title":
        return False
    with db_connection() as connection:
        previous = connection.execute(
            "SELECT artist, title FROM song_history WHERE station_id = ? ORDER BY id DESC LIMIT 1",
            (station["id"],),
        ).fetchone()
        if previous and previous["artist"] == artist and previous["title"] == title:
            return False
        connection.execute("""
            INSERT INTO song_history
                (station_id, station_name, shortcode, artist, title, album, artwork_url, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            station["id"], station["name"], station["shortcode"], artist, title,
            str(station.get("album") or ""), str(station.get("art") or ""), recorded_at,
        ))
    return True


def get_song_history(limit: int = 50, station_id: str | None = None) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), 500))
    with db_connection() as connection:
        if station_id:
            rows = connection.execute(
                "SELECT * FROM song_history WHERE station_id = ? ORDER BY id DESC LIMIT ?",
                (station_id, limit),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM song_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
    return [dict(row) for row in rows]
