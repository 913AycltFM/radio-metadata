from __future__ import annotations

import asyncio
import logging
import os
import re
import json
import xml.etree.ElementTree as ET
import subprocess
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
import hashlib
import hmac
import secrets
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Query, Response, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator
from urllib.parse import urlsplit

from app.outputs import DEFAULT_TEMPLATE, check_streaming_server, deliver_output
from app.metadata.merge import merge_metadata, MERGE_FIELDS
from app.metadata.rules import apply_data_rules, RULE_FIELDS, RULE_ACTIONS
from app.version import __version__

from app.database import (
    delete_input, get_song_history, clear_song_history, initialize_database, list_inputs, get_input,
    record_now_playing, save_input, get_webhook_input,
    delete_output, get_output, list_outputs, save_output,
    get_output_logs, record_output_log, list_rds_profiles, get_rds_profile, save_rds_profile, delete_rds_profile,
    list_scheduled_messages, get_scheduled_message, save_scheduled_message,
    delete_scheduled_message, get_active_scheduled_message,
    list_live_overrides, get_live_override, save_live_override,
    delete_live_override, get_active_live_override,
    list_merge_profiles, get_merge_profile, save_merge_profile,
    list_data_rules, get_data_rule, save_data_rule, delete_data_rule,
    list_input_schedules, get_input_schedule, save_input_schedule, delete_input_schedule,
    get_application_settings, save_application_settings,
    list_rds_outputs, get_rds_output, save_rds_output, delete_rds_output,
    list_artwork_entries, get_artwork_entry, save_artwork_entry, delete_artwork_entry,
)
from app.metadata.scheduling import resolve_input_schedule
from app.metadata.artwork import apply_artwork, preview_artwork
from app.auth import admin_exists, create_admin, create_session, delete_session, session_username, verify_admin


ROOT = Path(__file__).resolve().parent.parent
poll_task: asyncio.Task | None = None
poll_lock = asyncio.Lock()
latest_stations: list[dict[str, Any]] = []
last_polled: dict[str, float] = {}
last_scheduled_state: dict[str, str | None] = {}
last_live_override_state: dict[str, str | None] = {}
last_input_schedule_state: dict[str, str | None] = {}
logger = logging.getLogger("radio_metadata.outputs")
UPDATE_STATUS_FILE = Path(os.getenv("RADIO_METADATA_UPDATE_STATUS", "/var/lib/radio-metadata/update-status.json"))
GITHUB_REPO = "913AycltFM/radio-metadata"
update_lock = asyncio.Lock()


class AuthCredentials(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r'^[A-Za-z0-9_.-]+
    application_name: str | None = Field(default=None, min_length=1, max_length=80)
    default_poll_interval_seconds: int | None = Field(default=None, ge=5, le=300)
    dashboard_refresh_seconds: int | None = Field(default=None, ge=10, le=300)

    @field_validator("application_name")
    @classmethod
    def normalize_application_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Application name cannot be blank.")
        return value


class InputCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    input_type: Literal["azuracast", "webhook", "http", "rss", "tcp", "file"] = "azuracast"
    base_url: HttpUrl | None = None
    request_method: Literal["GET", "POST"] = "GET"
    auth_type: Literal["none", "bearer", "basic"] = "none"
    auth_token: str = Field(default="", max_length=2048)
    auth_username: str = Field(default="", max_length=300)
    auth_password: str = Field(default="", max_length=2048)
    custom_headers: dict[str, str] = Field(default_factory=dict)
    tcp_host: str = Field(default="", max_length=253)
    tcp_port: int | None = Field(default=None, ge=1, le=65535)
    file_path: str = Field(default="", max_length=2048)
    file_format: Literal["json"] = "json"
    field_mapping: dict[str, str] = Field(default_factory=lambda: {"artist":"artist","title":"title","album":"album","art":"artwork_url"})
    station_shortcode: str = Field(default="", max_length=120)
    station_id: str = Field(default="", max_length=120)
    enabled: bool = True
    poll_interval_seconds: int = Field(default=15, ge=5, le=300)

    @model_validator(mode="after")
    def validate_connector(self) -> "InputCreate":
        if self.input_type == "azuracast":
            if self.base_url is None or not self.station_shortcode.strip():
                raise ValueError("AzuraCast inputs require a server URL and station shortcode.")
        elif self.input_type == "webhook":
            if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", self.station_id.strip()):
                raise ValueError("Webhook inputs require a station ID using letters, numbers, dots, underscores, or hyphens.")
        elif self.input_type == "tcp":
            if not self.tcp_host.strip() or self.tcp_port is None:
                raise ValueError("Generic TCP inputs require a host and port.")
            allowed = {"artist","title","album","art","duration","dj","listeners","next_title"}
            if set(self.field_mapping)-allowed or not self.field_mapping.get("title"):
                raise ValueError("Map a JSON field to Title; only supported metadata fields can be mapped.")
        elif self.input_type == "file":
            if not self.file_path.strip() or not Path(self.file_path).is_absolute():
                raise ValueError("File inputs require an absolute path.")
            allowed = {"artist","title","album","art","duration","dj","listeners","next_title"}
            if set(self.field_mapping)-allowed or not self.field_mapping.get("title"):
                raise ValueError("Map a JSON file field to Title; only supported metadata fields can be mapped.")
        else:
            if self.base_url is None or self.base_url.scheme not in {"http", "https"}:
                raise ValueError("HTTP and RSS inputs require an HTTP or HTTPS URL.")
            if self.input_type == "http":
                if self.auth_type == "bearer" and not self.auth_token.strip():
                    raise ValueError("Enter a bearer token.")
                if self.auth_type == "basic" and not self.auth_username.strip():
                    raise ValueError("Enter a basic-auth username.")
                if len(self.custom_headers) > 20 or any(not re.fullmatch(r"[A-Za-z0-9-]{1,100}", k) or len(v)>2000 for k,v in self.custom_headers.items()):
                    raise ValueError("Custom headers are invalid.")
            allowed = {"artist","title","album","art","duration","dj","listeners","next_title"}
            if set(self.field_mapping)-allowed or not self.field_mapping.get("title"):
                raise ValueError("Map a JSON or feed field to Title; only supported metadata fields can be mapped.")
        return self


class InputUpdate(InputCreate):
    pass


class WebhookMetadata(BaseModel):
    artist: str = Field(default="", max_length=300)
    title: str = Field(min_length=1, max_length=500)
    album: str = Field(default="", max_length=300)
    artwork_url: str = Field(default="", max_length=2048)
    duration: int | None = Field(default=None, ge=0, le=86400)
    is_live: bool = False
    dj: str | None = Field(default=None, max_length=200)
    listeners: int | None = Field(default=None, ge=0, le=10000000)
    next_title: str = Field(default="", max_length=500)
    played_at: datetime | None = None

    @field_validator("title")
    @classmethod
    def validate_webhook_title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Title cannot be blank.")
        return value.strip()

    @field_validator("artwork_url")
    @classmethod
    def validate_webhook_artwork(cls, value: str) -> str:
        value = value.strip()
        if value and (urlsplit(value).scheme not in {"http", "https"} or not urlsplit(value).hostname):
            raise ValueError("Artwork URL must use HTTP or HTTPS.")
        return value

    @field_validator("played_at")
    @classmethod
    def validate_webhook_timestamp(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("played_at must include a timezone.")
        return value


class ArtworkEntry(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    station_id: str = Field(default="*", min_length=1, max_length=120)
    artist_match: str = Field(default="", max_length=300)
    album_match: str = Field(default="", max_length=300)
    match_type: Literal["exact", "contains"] = "exact"
    artwork_url: str = Field(min_length=8, max_length=2048)
    priority: int = Field(default=100, ge=0, le=10000)
    replace_existing: bool = False
    enabled: bool = True

    @field_validator("station_id")
    @classmethod
    def validate_artwork_station(cls, value: str) -> str:
        if value != "*" and not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("artist_match", "album_match")
    @classmethod
    def normalize_artwork_match(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_artwork_match_fields(self) -> "ArtworkEntry":
        if not self.artist_match and not self.album_match:
            raise ValueError("Enter an artist match, an album match, or both.")
        parsed = urlsplit(self.artwork_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Artwork URL must be an absolute HTTP or HTTPS URL.")
        if parsed.username or parsed.password:
            raise ValueError("Artwork URL cannot contain embedded credentials.")
        self.name = self.name.strip()
        self.artwork_url = self.artwork_url.strip()
        return self


class ArtworkPreview(BaseModel):
    station_id: str = "preview"
    metadata: dict[str, Any]


class RDSProfile(BaseModel):
    station_name: str = Field(min_length=1, max_length=100)
    region: Literal["rds", "rbds"] = "rbds"
    pi_code: str = Field(default="0000", pattern=r"^[0-9A-Fa-f]{4}$")
    ps_name: str = Field(default="RADIO", min_length=1, max_length=8)
    pty_code: int = Field(default=0, ge=0, le=31)
    radio_text: str = Field(default="", max_length=64)
    rt_plus_enabled: bool = False
    tp: bool = False
    ta: bool = False
    ms: bool = True
    af_frequencies: list[float] = Field(default_factory=list, max_length=25)
    enabled: bool = False

    @field_validator("ps_name")
    @classmethod
    def normalize_ps(cls, value: str) -> str:
        value = value.upper()
        if not value.isascii() or any(ord(char) < 32 for char in value):
            raise ValueError("PS must contain printable ASCII characters only")
        return value.ljust(8)

    @field_validator("pi_code")
    @classmethod
    def normalize_pi(cls, value: str) -> str:
        return value.upper()

    @field_validator("radio_text")
    @classmethod
    def validate_radio_text(cls, value: str) -> str:
        if not value.isascii() or any(ord(char) < 32 and char not in "\\r\\n\\t" for char in value):
            raise ValueError("RadioText must contain printable ASCII characters")
        return value

    @field_validator("af_frequencies")
    @classmethod
    def validate_af(cls, values: list[float]) -> list[float]:
        if any(not 87.5 <= value <= 108.0 for value in values):
            raise ValueError("AF frequencies must be between 87.5 and 108.0 MHz")
        if len(set(values)) != len(values):
            raise ValueError("AF frequencies must not contain duplicates")
        return values


class RDSOutput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    connection_type: Literal["ethernet", "serial_rs232", "usb", "builtin"] | None = None
    transport: Literal["tcp", "udp", "serial"] = "tcp"
    host: str = Field(default="", max_length=253)
    port: int | None = Field(default=None, ge=1, le=65535)
    serial_port: str = Field(default="", max_length=255)
    baud_rate: int = Field(default=9600, ge=300, le=921600)
    enabled: bool = False

    @model_validator(mode="after")
    def validate_transport(self) -> "RDSOutput":
        if self.connection_type is None:
            self.connection_type = "serial_rs232" if self.transport == "serial" else "ethernet"
        if self.connection_type == "ethernet" and self.transport not in {"tcp", "udp"}:
            raise ValueError("Ethernet connections require TCP or UDP.")
        if self.connection_type in {"serial_rs232", "usb"} and self.transport != "serial":
            raise ValueError("RS-232 and USB connections require a serial interface.")
        if self.transport in {"tcp", "udp"}:
            if not self.host.strip() or self.port is None:
                raise ValueError("Network connections require a host and port.")
        elif not self.serial_port.strip():
            raise ValueError("Serial and USB connections require a device path.")
        return self


class ScheduledMessage(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    station_id: str = Field(default="*", min_length=1, max_length=120)
    artist: str = Field(default="", max_length=300)
    title: str = Field(min_length=1, max_length=500)
    album: str = Field(default="", max_length=300)
    artwork_url: str = Field(default="", max_length=2048)
    starts_at: datetime
    ends_at: datetime
    enabled: bool = True

    @field_validator("station_id")
    @classmethod
    def validate_station_id(cls, value: str) -> str:
        if value != "*" and not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Schedule times must include a timezone.")
        return value.astimezone(timezone.utc)



class LiveOverride(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    station_id: str = Field(default="*", min_length=1, max_length=120)
    artist: str = Field(default="", max_length=300)
    title: str = Field(min_length=1, max_length=500)
    album: str = Field(default="", max_length=300)
    artwork_url: str = Field(default="", max_length=2048)
    expires_at: datetime | None = None
    enabled: bool = True

    @field_validator("station_id")
    @classmethod
    def validate_override_station_id(cls, value: str) -> str:
        if value != "*" and not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("expires_at")
    @classmethod
    def require_override_expiry_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None:
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("Expiry time must include a timezone.")
            return value.astimezone(timezone.utc)
        return value


class MergeProfile(BaseModel):
    station_id: str = Field(min_length=1, max_length=120)
    source_ids: list[str] = Field(default_factory=list, max_length=50)
    priorities: dict[str, list[str]] = Field(default_factory=dict)
    fallback: dict[str, str] = Field(default_factory=dict)

    @field_validator("station_id")
    @classmethod
    def validate_merge_station_id(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("source_ids")
    @classmethod
    def validate_merge_source_ids(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("Merge source IDs must be unique.")
        if any(not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", source_id) for source_id in value):
            raise ValueError("Source IDs may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("priorities")
    @classmethod
    def validate_merge_priorities(cls, value: dict[str, list[str]]) -> dict[str, list[str]]:
        unknown = set(value) - set(MERGE_FIELDS)
        if unknown:
            raise ValueError("Unsupported merge fields: " + ", ".join(sorted(unknown)))
        for field, ids in value.items():
            if len(ids) > 50 or len(set(ids)) != len(ids):
                raise ValueError(f"Priority list for {field} must have unique source IDs.")
            if any(not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", source_id) for source_id in ids):
                raise ValueError("Source IDs may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("fallback")
    @classmethod
    def validate_merge_fallback(cls, value: dict[str, str]) -> dict[str, str]:
        unknown = set(value) - set(MERGE_FIELDS)
        if unknown:
            raise ValueError("Unsupported fallback fields: " + ", ".join(sorted(unknown)))
        if any(len(item) > 1000 for item in value.values()):
            raise ValueError("Fallback values cannot exceed 1000 characters.")
        return value


class InputSchedule(BaseModel):
    station_id: str = Field(min_length=1, max_length=120)
    input_id: str = Field(min_length=1, max_length=120)
    days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6], min_length=1, max_length=7)
    start_time: str
    end_time: str
    timezone: str = Field(default="UTC", min_length=1, max_length=100)
    priority: int = Field(default=100, ge=0, le=10000)
    enabled: bool = True

    @field_validator("station_id", "input_id")
    @classmethod
    def validate_schedule_ids(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("IDs may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("days")
    @classmethod
    def validate_schedule_days(cls, values: list[int]) -> list[int]:
        if len(set(values)) != len(values) or any(day < 0 or day > 6 for day in values):
            raise ValueError("Days must be unique values from 0 (Monday) through 6 (Sunday).")
        return values

    @field_validator("start_time", "end_time")
    @classmethod
    def validate_schedule_time(cls, value: str) -> str:
        try:
            parsed = datetime.strptime(value, "%H:%M")
        except ValueError as exc:
            raise ValueError("Times must use 24-hour HH:MM format.") from exc
        return parsed.strftime("%H:%M")

    @field_validator("timezone")
    @classmethod
    def validate_schedule_timezone(cls, value: str) -> str:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Use a valid IANA time-zone name, such as America/Chicago.") from exc
        return value

class DataRule(BaseModel):
    station_id: str = Field(default="*", min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=100)
    field: str
    action: str
    find_text: str = Field(default="", max_length=500)
    replace_text: str = Field(default="", max_length=500)
    value: str = Field(default="", max_length=1000)
    max_length: int = Field(default=0, ge=0, le=1000)
    priority: int = Field(default=100, ge=0, le=10000)
    enabled: bool = True

    @field_validator("station_id")
    @classmethod
    def validate_rule_station(cls, value: str) -> str:
        if value != "*" and not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("field")
    @classmethod
    def validate_rule_field(cls, value: str) -> str:
        if value not in RULE_FIELDS:
            raise ValueError("Unsupported metadata field.")
        return value

    @field_validator("action")
    @classmethod
    def validate_rule_action(cls, value: str) -> str:
        if value not in RULE_ACTIONS:
            raise ValueError("Unsupported data rule action.")
        return value


class DataRulePreview(BaseModel):
    station_id: str = "preview"
    metadata: dict[str, Any]


class OutputCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    transport: Literal["http", "tcp", "udp", "icecast", "shoutcast"] = "http"
    method: Literal["GET", "POST"] = "POST"
    url: str = Field(default="", max_length=2048)
    server_url: str = Field(default="", max_length=2048)
    host: str = Field(default="", max_length=253)
    port: int | None = Field(default=None, ge=1, le=65535)
    append_newline: bool = True
    server_username: str = Field(default="admin", max_length=300)
    server_password: str = Field(default="", max_length=2048)
    mount: str = Field(default="", max_length=255)
    stream_id: int = Field(default=1, ge=1, le=10000)
    content_type: Literal["application/json", "text/plain", "application/x-www-form-urlencoded"] = "application/json"
    payload_template: str = Field(default=DEFAULT_TEMPLATE, max_length=20000)
    enabled: bool = True

    @model_validator(mode="after")
    def validate_destination(self) -> "OutputCreate":
        if self.transport in {"icecast", "shoutcast"}:
            self.url = self.server_url.strip()
        if self.transport in {"http", "icecast", "shoutcast"}:
            parsed = urlsplit(self.url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError("HTTP and streaming-server URLs must be absolute HTTP or HTTPS URLs.")
            if parsed.username or parsed.password or parsed.query or parsed.fragment:
                raise ValueError("Server URL must not contain credentials, query parameters, or a fragment.")
            if self.transport == "icecast" and not self.mount.strip().startswith("/"):
                raise ValueError("Icecast mountpoint must begin with /.")
        elif not self.host.strip() or self.port is None:
            raise ValueError("TCP and UDP outputs require a host and port.")
        return self


def output_payload(item: OutputCreate, output_id: str | None = None) -> dict[str, Any]:
    safe_id = output_id or re.sub(r"[^a-z0-9]+", "-", item.name.lower()).strip("-") or str(uuid4())
    return {
        "id": safe_id, "name": item.name.strip(), "transport": item.transport,
        "method": item.method, "url": item.url.strip(), "host": item.host.strip(),
        "port": item.port, "append_newline": item.append_newline,
        "server_username": item.server_username.strip(), "server_password": item.server_password,
        "mount": item.mount.strip(), "stream_id": item.stream_id,
        "content_type": item.content_type, "payload_template": item.payload_template,
        "enabled": item.enabled,
    }


def input_payload(
    item: InputCreate, input_id: str | None = None, webhook_secret_hash: str | None = None,
) -> dict[str, Any]:
    safe_id = input_id or re.sub(r"[^a-z0-9]+", "-", item.name.lower()).strip("-") or str(uuid4())
    return {
        "id": safe_id,
        "name": item.name.strip(),
        "input_type": item.input_type,
        "base_url": (f"tcp://{item.tcp_host.strip()}:{item.tcp_port}" if item.input_type == "tcp" else item.file_path.strip() if item.input_type == "file" else str(item.base_url).rstrip("/") if item.base_url else ""),
        "station_shortcode": item.station_shortcode.strip(),
        "station_id": item.station_id.strip(),
        "webhook_secret_hash": webhook_secret_hash,
        "input_config": json.dumps({"request_method":item.request_method,"auth_type":item.auth_type,"auth_token":item.auth_token,"auth_username":item.auth_username,"auth_password":item.auth_password,"custom_headers":item.custom_headers,"tcp_host":item.tcp_host,"tcp_port":item.tcp_port,"file_path":item.file_path,"file_format":item.file_format,"field_mapping":item.field_mapping}),
        "enabled": item.enabled,
        "poll_interval_seconds": item.poll_interval_seconds,
    }


async def dispatch_current_live_override(station_id: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    for station in latest_stations:
        key = str(station.get("station_id") or station.get("id") or "")
        if station_id != "*" and station_id not in {key, str(station.get("id") or "")}:
            continue
        active = get_active_live_override(key, now)
        state = f"{active['id']}:{active['updated_at']}" if active else None
        last_live_override_state[key] = state
        await dispatch_metadata(station)


async def dispatch_metadata(metadata: dict[str, Any]) -> None:
    station_key = str(metadata.get("station_id") or metadata.get("id") or "")
    now = datetime.now(timezone.utc).isoformat()
    override = get_active_live_override(station_key, now)
    if override:
        metadata = {
            **metadata,
            "artist": override["artist"],
            "title": override["title"],
            "album": override["album"],
            "art": override["artwork_url"],
            "live_override_id": override["id"],
            "live_override_name": override["name"],
            "metadata_override": "live",
        }
    else:
        active = get_active_scheduled_message(station_key, now)
        if active:
            metadata = {
                **metadata,
                "artist": active["artist"],
                "title": active["title"],
                "album": active["album"],
                "art": active["artwork_url"],
                "scheduled_message_id": active["id"],
                "scheduled_message_name": active["name"],
                "metadata_override": "scheduled",
            }
    metadata = apply_artwork(metadata, list_artwork_entries())
    metadata, accepted, applied_rules = apply_data_rules(metadata, list_data_rules(station_key or "*"), station_key or "*")
    if not accepted:
        logger.info("Metadata filtered by data rule(s): %s", ", ".join(applied_rules))
        return
    if applied_rules:
        metadata["applied_rule_ids"] = applied_rules
    destinations = [item for item in list_outputs(include_secrets=True) if item["enabled"]]
    if not destinations:
        return
    results = await asyncio.gather(
        *(deliver_output(destination, metadata) for destination in destinations),
        return_exceptions=True,
    )
    for destination, result in zip(destinations, results):
        if isinstance(result, Exception):
            result = {"success": False, "status_code": None, "message": str(result)[:500]}
        record_output_log(destination, metadata, result, datetime.now(timezone.utc).isoformat())
        if result["success"]:
            logger.info("Output %s delivered metadata via %s: %s", destination["name"], str(destination.get("transport") or "http").upper(), result["message"])
        else:
            logger.warning("Output %s failed: %s", destination["name"], result["message"])



def _read_json_path(data: Any, path: str) -> Any:
    value = data
    for part in path.split("."):
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return None
    return value


async def read_http_input(client: httpx.AsyncClient, source: dict[str, Any], *, record_history: bool = True) -> dict[str, Any]:
    config = json.loads(source.get("input_config") or "{}")
    headers = {"Accept": "application/json", **config.get("custom_headers", {})}
    auth = None
    if config.get("auth_type") == "bearer":
        headers["Authorization"] = "Bearer " + config.get("auth_token", "")
    elif config.get("auth_type") == "basic":
        auth = (config.get("auth_username", ""), config.get("auth_password", ""))
    result = {"id": source["id"], "name": source["name"], "shortcode": source["id"], "input_type": "http", "online": False}
    try:
        method = config.get("request_method", "GET")
        response = await client.request(method, source["base_url"], headers=headers, auth=auth, json={} if method == "POST" else None)
        response.raise_for_status()
        if len(response.content) > 262144:
            raise ValueError("Metadata response exceeds 256 KiB.")
        data = response.json()
        mapping = config.get("field_mapping", {})
        values = {key: _read_json_path(data, path) for key, path in mapping.items()}
        title = str(values.get("title") or "").strip()
        if not title:
            raise ValueError("Mapped Title field is empty or missing.")
        result.update({"online": True, "title": title, "artist": str(values.get("artist") or ""), "album": str(values.get("album") or ""), "art": str(values.get("art") or ""), "duration": values.get("duration"), "dj": values.get("dj"), "listeners": values.get("listeners"), "next_title": str(values.get("next_title") or ""), "received_at": datetime.now(timezone.utc).isoformat()})
        if record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        result["error"] = str(exc)
    return result


async def read_rss_input(client: httpx.AsyncClient, source: dict[str, Any], *, record_history: bool = True) -> dict[str, Any]:
    config = json.loads(source.get("input_config") or "{}")
    result = {"id": source["id"], "name": source["name"], "shortcode": source["id"], "input_type": "rss", "online": False}
    try:
        response = await client.get(source["base_url"], headers={"Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"})
        response.raise_for_status()
        if len(response.content) > 262144:
            raise ValueError("RSS response exceeds 256 KiB.")
        root = ET.fromstring(response.content)
        entries = [node for node in root.iter() if node.tag.rsplit("}", 1)[-1].lower() in {"item", "entry"}]
        if not entries:
            raise ValueError("The feed contains no RSS items or Atom entries.")
        entry = entries[0]
        fields = {}
        for node in list(entry):
            name = node.tag.rsplit("}", 1)[-1].lower()
            value = "".join(node.itertext()).strip()
            if value and name not in fields:
                fields[name] = value
        mapping = config.get("field_mapping") or {"title": "title"}
        values = {key: fields.get(str(path).rsplit(".", 1)[-1].lower(), "") for key, path in mapping.items()}
        title = str(values.get("title") or "").strip()
        if not title:
            raise ValueError("Mapped RSS Title field is empty or missing.")
        result.update({
            "online": True, "title": title, "artist": str(values.get("artist") or ""),
            "album": str(values.get("album") or ""), "art": str(values.get("art") or ""),
            "duration": values.get("duration"), "dj": values.get("dj"),
            "listeners": values.get("listeners"), "next_title": str(values.get("next_title") or ""),
            "received_at": datetime.now(timezone.utc).isoformat(),
        })
        if record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (httpx.HTTPError, ET.ParseError, ValueError, TypeError) as exc:
        result["error"] = str(exc)
    return result


async def read_tcp_input(source: dict[str, Any], *, record_history: bool = True) -> dict[str, Any]:
    config = json.loads(source.get("input_config") or "{}")
    host, port = str(config.get("tcp_host") or ""), int(config.get("tcp_port") or 0)
    result = {"id": source["id"], "name": source["name"], "shortcode": source["id"], "input_type": "tcp", "online": False}
    writer = None
    try:
        if not host or not 1 <= port <= 65535:
            raise ValueError("TCP host or port is not configured.")
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port, limit=262145), timeout=4.0)
        line = await asyncio.wait_for(reader.readline(), timeout=4.0)
        if not line:
            raise ValueError("TCP peer closed the connection without sending metadata.")
        if len(line) > 262144:
            raise ValueError("TCP metadata line exceeds 256 KiB.")
        data = json.loads(line.decode("utf-8-sig").strip())
        if not isinstance(data, dict):
            raise ValueError("TCP metadata message must be a JSON object.")
        mapping = config.get("field_mapping", {})
        values = {key: _read_json_path(data, path) for key, path in mapping.items()}
        title = str(values.get("title") or "").strip()
        if not title:
            raise ValueError("Mapped TCP Title field is empty or missing.")
        result.update({
            "online": True, "title": title, "artist": str(values.get("artist") or ""),
            "album": str(values.get("album") or ""), "art": str(values.get("art") or ""),
            "duration": values.get("duration"), "dj": values.get("dj"),
            "listeners": values.get("listeners"), "next_title": str(values.get("next_title") or ""),
            "received_at": datetime.now(timezone.utc).isoformat(),
        })
        if record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (OSError, asyncio.TimeoutError, ValueError, TypeError, json.JSONDecodeError) as exc:
        result["error"] = str(exc) or "TCP metadata connection failed."
    finally:
        if writer is not None:
            writer.close()
            with suppress(Exception):
                await writer.wait_closed()
    return result


async def read_file_input(source: dict[str, Any], *, record_history: bool = True) -> dict[str, Any]:
    config = json.loads(source.get("input_config") or "{}")
    path = str(config.get("file_path") or source.get("base_url") or "")
    result = {"id": source["id"], "name": source["name"], "shortcode": source["id"], "input_type": "file", "online": False}
    try:
        if not path or not Path(path).is_absolute():
            raise ValueError("An absolute metadata file path is required.")
        content = await asyncio.to_thread(Path(path).read_bytes)
        if len(content) > 262144:
            raise ValueError("Metadata file exceeds 256 KiB.")
        data = json.loads(content.decode("utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("Metadata file must contain a JSON object.")
        mapping = config.get("field_mapping", {})
        values = {key: _read_json_path(data, field_path) for key, field_path in mapping.items()}
        title = str(values.get("title") or "").strip()
        if not title:
            raise ValueError("Mapped file Title field is empty or missing.")
        result.update({
            "online": True, "title": title, "artist": str(values.get("artist") or ""),
            "album": str(values.get("album") or ""), "art": str(values.get("art") or ""),
            "duration": values.get("duration"), "dj": values.get("dj"),
            "listeners": values.get("listeners"), "next_title": str(values.get("next_title") or ""),
            "received_at": datetime.now(timezone.utc).isoformat(),
        })
        if record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (OSError, UnicodeDecodeError, ValueError, TypeError, json.JSONDecodeError) as exc:
        result["error"] = str(exc)
    return result


async def read_station(client: httpx.AsyncClient, source: dict[str, Any], *, record_history: bool = True) -> dict[str, Any]:
    if source.get("input_type") == "http":
        return await read_http_input(client, source, record_history=record_history)
    if source.get("input_type") == "rss":
        return await read_rss_input(client, source, record_history=record_history)
    if source.get("input_type") == "tcp":
        return await read_tcp_input(source, record_history=record_history)
    if source.get("input_type") == "file":
        return await read_file_input(source, record_history=record_history)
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
        if result["online"] and record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
        result["error"] = str(exc)
    return result


async def poll_sources(due_only: bool = False) -> list[dict[str, Any]]:
    global latest_stations, last_polled
    async with poll_lock:
        all_enabled_inputs = [item for item in list_inputs() if item["enabled"]]
        sources = [item for item in all_enabled_inputs if item["input_type"] in {"azuracast", "http", "rss", "tcp", "file"}]
        active_ids = {item["id"] for item in all_enabled_inputs}
        latest_by_id = {item["id"]: item for item in latest_stations if item["id"] in active_ids}
        now = asyncio.get_running_loop().time()
        if due_only:
            sources_to_read = [item for item in sources if now - last_polled.get(item["id"], 0) >= item["poll_interval_seconds"]]
        else:
            sources_to_read = sources
        changed_ids: set[str] = set()
        if sources_to_read:
            timeout = httpx.Timeout(8.0, connect=4.0)
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                # Public input listings deliberately omit connector secrets. Load the
                # private configuration only for the internal polling operation.
                configured_sources = [
                    {**item, **(get_input(item["id"]) or {})}
                    for item in sources_to_read
                ]
                values = await asyncio.gather(*(read_station(client, item) for item in configured_sources))
            for item, value in zip(sources_to_read, values):
                if value.get("metadata_changed") and value.get("online"):
                    changed_ids.add(value["id"])
                latest_by_id[item["id"]] = value
                last_polled[item["id"]] = now
        latest_stations = [latest_by_id[item["id"]] for item in all_enabled_inputs if item["id"] in latest_by_id]
        if changed_ids:
            all_schedules = list_input_schedules()
            scheduled_source_ids = {item["input_id"] for item in all_schedules if item["enabled"]}
            scheduled_station_ids = {item["station_id"] for item in all_schedules if item["enabled"]}
            handled_sources: set[str] = set(scheduled_source_ids)
            profiles = list_merge_profiles()
            for profile in profiles:
                priorities = profile.get("priorities") or {}
                configured_ids = set(profile.get("source_ids") or [])
                if not configured_ids:
                    configured_ids = {source_id for ids in priorities.values() for source_id in ids}
                if not configured_ids:
                    configured_ids = {item["id"] for item in sources}
                affected = changed_ids & configured_ids
                if not affected:
                    continue
                merge_sources = [item for item in latest_stations if item["id"] in configured_ids]
                if not merge_sources:
                    continue
                merged = merge_metadata(merge_sources, priorities, profile.get("fallback") or {})
                merged["id"] = profile["station_id"]
                merged["name"] = next((item["name"] for item in merge_sources if item["id"] == profile["station_id"]), profile["station_id"])
                merged["shortcode"] = next((item["shortcode"] for item in merge_sources if item["id"] == profile["station_id"]), profile["station_id"])
                merged["online"] = any(item.get("online") for item in merge_sources)
                await dispatch_metadata(merged)
                handled_sources.update(affected)
            for source_id in changed_ids - handled_sources:
                source = next((item for item in latest_stations if item["id"] == source_id), None)
                if source:
                    await dispatch_metadata(source)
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


def resolve_scheduled_station(station_id: str, now: datetime | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    configured = list_input_schedules(station_id)
    source_map = {item["id"]: item for item in latest_stations}
    resolution = resolve_input_schedule(configured, source_map, now)
    selected = source_map.get(str(resolution.get("selected_input_id") or ""))
    if not selected:
        return resolution, {}
    station = {
        **selected,
        "id": station_id,
        "name": station_id,
        "shortcode": station_id,
        "scheduled_input_id": selected["id"],
        "scheduled_input_name": selected.get("name", selected["id"]),
    }
    return resolution, station


async def input_schedule_loop() -> None:
    global last_input_schedule_state
    while True:
        try:
            station_ids = sorted({item["station_id"] for item in list_input_schedules()})
            current_ids: set[str] = set()
            now = datetime.now(timezone.utc)
            for station_id in station_ids:
                resolution, station = resolve_scheduled_station(station_id, now)
                selected_id = resolution.get("selected_input_id")
                signature = "|".join(str(station.get(key) or "") for key in ("artist", "title", "album", "art")) if station else ""
                state = f"{resolution.get('selected_schedule_id')}:{selected_id}:{signature}" if selected_id else None
                previous = last_input_schedule_state.get(station_id)
                last_input_schedule_state[station_id] = state
                current_ids.add(station_id)
                if state != previous and station:
                    await dispatch_metadata(station)
            for station_id in set(last_input_schedule_state) - current_ids:
                last_input_schedule_state.pop(station_id, None)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Input scheduling loop failed")
        await asyncio.sleep(1)


async def scheduled_message_loop() -> None:
    global last_scheduled_state
    while True:
        try:
            now = datetime.now(timezone.utc).isoformat()
            active_ids: set[str] = set()
            for station in latest_stations:
                station_id = str(station.get("station_id") or station.get("id") or "")
                if not station_id:
                    continue
                live_override = get_active_live_override(station_id, now)
                live_state = f"{live_override['id']}:{live_override['updated_at']}" if live_override else None
                previous_live_state = last_live_override_state.get(station_id)
                last_live_override_state[station_id] = live_state
                if live_state != previous_live_state and (live_state is not None or previous_live_state is not None):
                    await dispatch_metadata(station)
                active = get_active_scheduled_message(station_id, now)
                state = f"{active['id']}:{active['updated_at']}" if active else None
                previous = last_scheduled_state.get(station_id)
                last_scheduled_state[station_id] = state
                active_ids.add(station_id)
                if state != previous and (state is not None or previous is not None):
                    await dispatch_metadata(station)
            for station_id in set(last_scheduled_state) - active_ids:
                last_scheduled_state.pop(station_id, None)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Scheduled message processing failed")
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(_: FastAPI):
    global poll_task
    initialize_database()
    poll_task = asyncio.create_task(polling_loop(), name="radio-metadata-poller")
    schedule_task = asyncio.create_task(scheduled_message_loop(), name="radio-metadata-scheduler")
    input_schedule_task = asyncio.create_task(input_schedule_loop(), name="radio-metadata-input-scheduler")
    yield
    schedule_task.cancel()
    with suppress(asyncio.CancelledError):
        await schedule_task
    input_schedule_task.cancel()
    with suppress(asyncio.CancelledError):
        await input_schedule_task
    if poll_task:
        poll_task.cancel()
        with suppress(asyncio.CancelledError):
            await poll_task


app = FastAPI(
    title="Radio Metadata",
    description="Radio metadata management and integration API.",
    version=__version__,
    lifespan=lifespan,
)

_auth_attempts: dict[str, list[float]] = {}


@app.middleware("http")
async def require_dashboard_login(request: Request, call_next):
    path = request.url.path
    public = (
        path == "/login"
        or path in {"/api/auth/status", "/api/auth/setup", "/api/auth/login"}
        or path.startswith("/static/")
        or path.startswith("/api/webhooks/")
    )
    if os.getenv("RADIO_METADATA_TESTING") == "1" or public:
        return await call_next(request)
    username = session_username(request.cookies.get("radio_metadata_session"))
    if username:
        request.state.auth_username = username
        return await call_next(request)
    if path == "/" or not path.startswith("/api/"):
        return RedirectResponse("/login", status_code=303)
    return Response(json.dumps({"detail": "Sign in to continue."}), status_code=401, media_type="application/json")


@app.get("/login")
async def login_page() -> FileResponse:
    return FileResponse(ROOT / "static" / "login.html")


@app.get("/api/auth/status")
async def auth_status(request: Request) -> dict[str, Any]:
    username = session_username(request.cookies.get("radio_metadata_session"))
    return {"setup_required": not admin_exists(), "authenticated": bool(username), "username": username}


def set_auth_cookie(response: Response, request: Request, token: str) -> None:
    secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").lower() == "https"
    response.set_cookie("radio_metadata_session", token, max_age=43200, httponly=True,
                        secure=secure, samesite="strict", path="/")


@app.post("/api/auth/setup")
async def setup_admin(item: AuthCredentials, request: Request) -> Response:
    if admin_exists():
        raise HTTPException(status_code=409, detail="Administrator setup has already been completed.")
    if not create_admin(item.username, item.password):
        raise HTTPException(status_code=409, detail="Administrator setup has already been completed.")
    token = create_session(item.username)
    response = Response(json.dumps({"authenticated": True, "username": item.username.lower()}), media_type="application/json")
    set_auth_cookie(response, request, token)
    return response


@app.post("/api/auth/login")
async def login(item: AuthCredentials, request: Request) -> Response:
    ip = request.client.host if request.client else "unknown"
    now = asyncio.get_running_loop().time()
    recent = [stamp for stamp in _auth_attempts.get(ip, []) if now - stamp < 600]
    if len(recent) >= 10:
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Wait ten minutes and try again.")
    if not verify_admin(item.username, item.password):
        recent.append(now)
        _auth_attempts[ip] = recent
        raise HTTPException(status_code=401, detail="Incorrect username or password.")
    _auth_attempts.pop(ip, None)
    token = create_session(item.username)
    response = Response(json.dumps({"authenticated": True, "username": item.username.lower()}), media_type="application/json")
    set_auth_cookie(response, request, token)
    return response


@app.post("/api/auth/logout")
async def logout(request: Request) -> Response:
    delete_session(request.cookies.get("radio_metadata_session"))
    response = Response(json.dumps({"logged_out": True}), media_type="application/json")
    response.delete_cookie("radio_metadata_session", path="/", httponly=True, samesite="strict")
    return response





@app.get("/api/settings")
async def application_settings() -> dict[str, Any]:
    return {"settings": get_application_settings()}


@app.put("/api/settings")
async def update_application_settings(item: ApplicationSettingsUpdate) -> dict[str, Any]:
    payload = item.model_dump(exclude_unset=True, exclude_none=True)
    if not payload:
        raise HTTPException(status_code=400, detail="No settings were provided.")
    settings = save_application_settings(payload)
    return {"settings": settings, "message": "Application settings saved."}


@app.get("/api/update")
async def check_update() -> dict[str, Any]:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=15.0, headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}) as client:
                response = await client.get(f"https://api.github.com/repos/{GITHUB_REPO}/commits/main")
                response.raise_for_status()
                latest = response.json()
            local = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5, check=True).stdout.strip()
            latest_sha = latest["sha"]
            return {"current_version": app.version, "current_commit": local[:7], "latest_commit": latest_sha[:7], "update_available": local != latest_sha, "checked_at": datetime.now(timezone.utc).isoformat()}
        except (httpx.HTTPError, KeyError, OSError, subprocess.SubprocessError) as exc:
            last_error = exc
            if attempt < 2:
                await asyncio.sleep(1.5 * (attempt + 1))
    raise HTTPException(status_code=503, detail=f"Unable to check GitHub after 3 attempts: {last_error}") from last_error


def write_update_status(state: str, message: str) -> None:
    UPDATE_STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {"state": state, "message": message, "updated_at": datetime.now(timezone.utc).isoformat()}
    temporary = UPDATE_STATUS_FILE.with_name(UPDATE_STATUS_FILE.name + ".tmp")
    temporary.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(temporary, UPDATE_STATUS_FILE)


@app.get("/api/update/status")
async def update_status() -> dict[str, Any]:
    if not UPDATE_STATUS_FILE.exists():
        return {"state": "idle", "message": "No update has been run yet."}
    try:
        result = json.loads(UPDATE_STATUS_FILE.read_text(encoding="utf-8"))
        if result.get("state") not in {"idle", "starting", "running", "success", "failed"}:
            return {"state": "unknown", "message": "The updater returned an unrecognized status."}
        return result
    except (OSError, ValueError):
        return {"state": "unknown", "message": "Update status is temporarily unavailable."}


@app.post("/api/update")
async def start_update() -> dict[str, str]:
    async with update_lock:
        status = await update_status()
        if status.get("state") in {"starting", "running"}:
            raise HTTPException(status_code=409, detail="An update is already running.")
        helper = "/usr/local/sbin/radio-metadata-update"
        if not Path(helper).is_file():
            raise HTTPException(status_code=503, detail="Updater is not installed. Re-run the latest installer first.")
        write_update_status("starting", "Preparing the update service.")
        try:
            result = subprocess.run(
                ["sudo", "-n", helper],
                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                timeout=12, check=False,
            )
            if result.returncode != 0:
                detail = (result.stderr or result.stdout or "The updater could not be launched.").strip()[-1000:]
                write_update_status("failed", f"Unable to launch updater: {detail}")
                raise HTTPException(status_code=503, detail=f"Unable to launch updater: {detail}")
        except subprocess.TimeoutExpired as exc:
            write_update_status("failed", "The updater launch command timed out. No update was confirmed.")
            raise HTTPException(status_code=503, detail="The updater launch command timed out.") from exc
        except OSError as exc:
            write_update_status("failed", f"Unable to launch updater: {exc}")
            raise HTTPException(status_code=503, detail=f"Unable to launch updater: {exc}") from exc
        return {"status": "started", "message": "Update service accepted the job. Monitoring will continue through the restart."}


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "application": "radio-metadata", "version": app.version}


@app.get("/api/inputs")
async def inputs() -> dict[str, Any]:
    items = list_inputs()
    return {"count": len(items), "inputs": items}


async def run_input_connection_test(source: dict[str, Any]) -> dict[str, Any]:
    """Test an input without saving it or adding a song-history entry."""
    timeout = httpx.Timeout(8.0, connect=4.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        result = await read_station(client, source, record_history=False)
    summary = {"name": source["name"], "base_url": source["base_url"], "station_shortcode": source["station_shortcode"], "input_type": source["input_type"]}
    if result.get("error"):
        return {"success": False, "online": False, "input": summary, "error": result["error"]}
    return {
        "success": bool(result.get("online")),
        "online": bool(result.get("online")),
        "input": summary,
        "metadata": {key: result.get(key) for key in ("artist", "title", "album", "art", "is_live", "dj", "listeners", "next_title")},
        "checked_at": result.get("received_at"),
        "message": "Connection successful; station metadata was received." if result.get("online") else "The API responded, but the station reports that it is offline.",
    }


@app.post("/api/inputs/test")
async def test_input_connection(item: InputCreate) -> dict[str, Any]:
    source = input_payload(item)
    source["id"] = "connection-test"
    return await run_input_connection_test(source)


@app.post("/api/inputs/{input_id}/test")
async def test_saved_input_connection(input_id: str) -> dict[str, Any]:
    from app.database import get_input
    source = get_input(input_id)
    if not source:
        raise HTTPException(status_code=404, detail="Input not found")
    return await run_input_connection_test(source)


@app.post("/api/inputs", status_code=201)
async def create_input(item: InputCreate) -> dict[str, Any]:
    payload = input_payload(item)
    if any(existing["id"] == payload["id"] for existing in list_inputs()):
        payload["id"] = f"{payload['id']}-{uuid4().hex[:6]}"
    response: dict[str, Any] = {"input": None}
    if item.input_type == "webhook":
        token = secrets.token_urlsafe(32)
        payload["webhook_secret_hash"] = hashlib.sha256(token.encode("utf-8")).hexdigest()
        response["webhook_token"] = token
        response["webhook_url"] = f"/api/webhooks/{payload['id']}"
    response["input"] = save_input(payload)
    return response


@app.put("/api/inputs/{input_id}")
async def update_input(input_id: str, item: InputUpdate) -> dict[str, Any]:
    from app.database import get_input
    existing = get_input(input_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Input not found")
    payload = input_payload(item, input_id)
    if item.input_type == "http" and existing.get("input_config"):
        previous_config = json.loads(existing["input_config"] or "{}")
        next_config = json.loads(payload["input_config"])
        if item.auth_type == previous_config.get("auth_type"):
            for secret in ("auth_token", "auth_username", "auth_password"):
                if not next_config.get(secret) and previous_config.get(secret):
                    next_config[secret] = previous_config[secret]
        payload["input_config"] = json.dumps(next_config)
    return {"input": save_input(payload)}


@app.post("/api/inputs/{input_id}/rotate-secret")
async def rotate_webhook_secret(input_id: str) -> dict[str, Any]:
    source = get_webhook_input(input_id)
    if not source:
        raise HTTPException(status_code=404, detail="Webhook input not found")
    token = secrets.token_urlsafe(32)
    from app.database import save_input as persist_input
    existing = next((item for item in list_inputs() if item["id"] == input_id), None)
    if not existing:
        raise HTTPException(status_code=404, detail="Input not found")
    payload = {**existing, "webhook_secret_hash": hashlib.sha256(token.encode("utf-8")).hexdigest()}
    saved = persist_input(payload)
    return {"input": saved, "webhook_token": token, "webhook_url": f"/api/webhooks/{input_id}"}


@app.post("/api/webhooks/{input_id}")
async def receive_webhook(input_id: str, request: Request) -> dict[str, Any]:
    source = get_webhook_input(input_id)
    if not source or not source["enabled"]:
        raise HTTPException(status_code=404, detail="Webhook input not found or disabled")
    supplied = request.headers.get("x-radio-metadata-token", "")
    authorization = request.headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    expected = source.get("webhook_secret_hash") or ""
    actual = hashlib.sha256(supplied.encode("utf-8")).hexdigest() if supplied else ""
    if not supplied or not hmac.compare_digest(actual, expected):
        raise HTTPException(status_code=401, detail="Invalid webhook token")
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail="Content-Type must be application/json")
    raw = await request.body()
    if len(raw) > 65536:
        raise HTTPException(status_code=413, detail="Webhook payload exceeds 64 KiB")
    try:
        item = WebhookMetadata.model_validate_json(raw)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Invalid metadata payload") from exc
    received_at = datetime.now(timezone.utc)
    played_at = item.played_at or received_at
    metadata = {
        "id": source["id"], "station_id": source.get("station_id") or source["id"], "name": source["name"],
        "shortcode": source.get("station_id") or source["id"],
        "input_type": "webhook", "online": True,
        "artist": item.artist.strip(), "title": item.title.strip(),
        "album": item.album.strip(), "art": item.artwork_url.strip(),
        "duration": item.duration, "is_live": item.is_live,
        "dj": item.dj, "listeners": item.listeners,
        "next_title": item.next_title.strip(),
        "received_at": received_at.isoformat(),
        "played_at": played_at.astimezone(timezone.utc).isoformat(),
    }
    changed = record_now_playing(metadata, metadata["received_at"])
    metadata["metadata_changed"] = changed
    latest_stations[:] = [value for value in latest_stations if value.get("id") != source["id"]]
    latest_stations.append(metadata)
    if changed:
        await dispatch_metadata(metadata)
    return {"accepted": True, "metadata_changed": changed, "station_id": metadata["shortcode"]}


@app.delete("/api/inputs/{input_id}", status_code=204)
async def remove_input(input_id: str) -> Response:
    if not delete_input(input_id):
        raise HTTPException(status_code=404, detail="Input not found")
    return Response(status_code=204)


@app.get("/api/merge")
async def merge_profiles() -> dict[str, Any]:
    profiles = list_merge_profiles()
    return {"count": len(profiles), "profiles": profiles, "fields": list(MERGE_FIELDS)}


@app.get("/api/merge/{station_id}")
async def get_station_merge_profile(station_id: str) -> dict[str, Any]:
    profile = get_merge_profile(station_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Merge profile not found")
    return {"profile": profile}


@app.put("/api/merge/{station_id}")
async def put_station_merge_profile(station_id: str, item: MergeProfile) -> dict[str, Any]:
    if station_id != item.station_id:
        raise HTTPException(status_code=400, detail="Station ID in URL and request body must match.")
    known_sources = {source["id"] for source in list_inputs()}
    priority_sources = {source_id for ids in item.priorities.values() for source_id in ids}
    referenced_sources = set(item.source_ids) | priority_sources
    unknown_sources = referenced_sources - known_sources
    if unknown_sources:
        raise HTTPException(status_code=422, detail="Unknown input source IDs: " + ", ".join(sorted(unknown_sources)))
    if item.source_ids:
        outside_group = priority_sources - set(item.source_ids)
        if outside_group:
            raise HTTPException(
                status_code=422,
                detail="Field-priority sources must be members of the configured source group: " + ", ".join(sorted(outside_group)),
            )
    saved = save_merge_profile(item.model_dump())
    return {"profile": saved}


@app.post("/api/merge/{station_id}/preview")
async def preview_station_merge(station_id: str) -> dict[str, Any]:
    profile = get_merge_profile(station_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Merge profile not found")
    source_ids = set(profile.get("source_ids") or [])
    if not source_ids:
        source_ids = {source_id for ids in profile["priorities"].values() for source_id in ids}
    sources = [
        source for source in latest_stations
        if not source_ids or source["id"] in source_ids
    ]
    return {"station_id": station_id, "merged": merge_metadata(
        sources, profile["priorities"], profile["fallback"]
    ), "source_count": len(sources), "preview_only": True}


def input_schedule_payload(item: InputSchedule, schedule_id: str | None = None) -> dict[str, Any]:
    if item.start_time == item.end_time:
        raise HTTPException(status_code=422, detail="Start and end times must be different.")
    if not any(source["id"] == item.input_id for source in list_inputs()):
        raise HTTPException(status_code=422, detail="Input source does not exist.")
    return {
        "id": schedule_id or str(uuid4()),
        "station_id": item.station_id,
        "input_id": item.input_id,
        "days": item.days,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "timezone": item.timezone,
        "priority": item.priority,
        "enabled": item.enabled,
    }


@app.get("/api/input-schedules")
async def input_schedules(station_id: str | None = None) -> dict[str, Any]:
    values = list_input_schedules(station_id)
    return {"count": len(values), "schedules": values, "weekdays": [
        {"value": 0, "label": "Monday"}, {"value": 1, "label": "Tuesday"},
        {"value": 2, "label": "Wednesday"}, {"value": 3, "label": "Thursday"},
        {"value": 4, "label": "Friday"}, {"value": 5, "label": "Saturday"},
        {"value": 6, "label": "Sunday"},
    ]}


@app.post("/api/input-schedules", status_code=201)
async def create_input_schedule(item: InputSchedule) -> dict[str, Any]:
    payload = input_schedule_payload(item)
    return {"schedule": save_input_schedule(payload)}


@app.put("/api/input-schedules/{schedule_id}")
async def update_input_schedule(schedule_id: str, item: InputSchedule) -> dict[str, Any]:
    if not get_input_schedule(schedule_id):
        raise HTTPException(status_code=404, detail="Input schedule not found.")
    return {"schedule": save_input_schedule(input_schedule_payload(item, schedule_id))}


@app.delete("/api/input-schedules/{schedule_id}", status_code=204)
async def remove_input_schedule(schedule_id: str) -> Response:
    if not delete_input_schedule(schedule_id):
        raise HTTPException(status_code=404, detail="Input schedule not found.")
    return Response(status_code=204)


@app.get("/api/input-schedules/resolve/{station_id}")
async def resolve_station_input_schedule(station_id: str) -> dict[str, Any]:
    configured = list_input_schedules(station_id)
    current_inputs = {item["id"]: item for item in latest_stations}
    if not latest_stations:
        await poll_once()
        current_inputs = {item["id"]: item for item in latest_stations}
    result = resolve_input_schedule(configured, current_inputs)
    return {"station_id": station_id, "resolution": result, "checked_at": datetime.now(timezone.utc).isoformat()}


@app.get("/api/rules")
async def data_rules(station_id: str | None = None) -> dict[str, Any]:
    rules = list_data_rules(station_id)
    return {"count": len(rules), "rules": rules, "fields": list(RULE_FIELDS), "actions": list(RULE_ACTIONS)}


@app.post("/api/rules")
async def create_data_rule(item: DataRule) -> dict[str, Any]:
    payload = item.model_dump()
    payload["id"] = str(uuid4())
    return {"rule": save_data_rule(payload)}


@app.put("/api/rules/{rule_id}")
async def update_data_rule(rule_id: str, item: DataRule) -> dict[str, Any]:
    if not get_data_rule(rule_id):
        raise HTTPException(status_code=404, detail="Data rule not found")
    return {"rule": save_data_rule({**item.model_dump(), "id": rule_id})}


@app.delete("/api/rules/{rule_id}")
async def remove_data_rule(rule_id: str) -> Response:
    if not delete_data_rule(rule_id):
        raise HTTPException(status_code=404, detail="Data rule not found")
    return Response(status_code=204)


@app.post("/api/rules/preview")
async def preview_data_rules(item: DataRulePreview) -> dict[str, Any]:
    rules = list_data_rules(item.station_id)
    transformed, accepted, applied = apply_data_rules(item.metadata, rules, item.station_id)
    return {"metadata": transformed, "accepted": accepted, "applied_rule_ids": applied, "preview_only": True}




@app.get("/api/artwork")
async def artwork_library() -> dict[str, Any]:
    entries = list_artwork_entries()
    return {"count": len(entries), "entries": entries}


@app.post("/api/artwork", status_code=201)
async def create_artwork_entry(item: ArtworkEntry) -> dict[str, Any]:
    payload = item.model_dump()
    payload["id"] = re.sub(r"[^a-z0-9]+", "-", item.name.lower()).strip("-") or str(uuid4())
    if get_artwork_entry(payload["id"]):
        payload["id"] = f"{payload['id']}-{uuid4().hex[:6]}"
    return {"entry": save_artwork_entry(payload)}


@app.put("/api/artwork/{entry_id}")
async def update_artwork_entry(entry_id: str, item: ArtworkEntry) -> dict[str, Any]:
    if not get_artwork_entry(entry_id):
        raise HTTPException(status_code=404, detail="Artwork entry not found.")
    return {"entry": save_artwork_entry({**item.model_dump(), "id": entry_id})}


@app.delete("/api/artwork/{entry_id}")
async def remove_artwork_entry(entry_id: str) -> dict[str, Any]:
    if not delete_artwork_entry(entry_id):
        raise HTTPException(status_code=404, detail="Artwork entry not found.")
    return {"deleted": True, "entry_id": entry_id}


@app.post("/api/artwork/preview")
async def preview_artwork_match(item: ArtworkPreview) -> dict[str, Any]:
    metadata = dict(item.metadata)
    metadata.setdefault("station_id", item.station_id)
    return preview_artwork(metadata, list_artwork_entries())

@app.get("/api/rds")
async def rds_profiles() -> dict[str, Any]:
    profiles = list_rds_profiles()
    return {"count": len(profiles), "profiles": profiles}


@app.put("/api/rds/{station_id}")
async def update_rds_profile(station_id: str, item: RDSProfile) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", station_id):
        raise HTTPException(status_code=400, detail="Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
    payload = item.model_dump()
    payload["station_id"] = station_id
    saved = save_rds_profile(payload)
    return {"profile": saved}


@app.delete("/api/rds/{station_id}")
async def remove_rds_profile(station_id: str) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", station_id):
        raise HTTPException(status_code=400, detail="Invalid station ID.")
    if not delete_rds_profile(station_id):
        raise HTTPException(status_code=404, detail="RDS profile not found.")
    return {"deleted": True, "station_id": station_id}


@app.get("/api/rds/outputs")
async def rds_output_list() -> dict[str, Any]:
    items = list_rds_outputs()
    return {"count": len(items), "outputs": items}


@app.post("/api/rds/outputs", status_code=201)
async def create_rds_output(item: RDSOutput) -> dict[str, Any]:
    payload = item.model_dump()
    payload["id"] = re.sub(r"[^a-z0-9]+", "-", item.name.lower()).strip("-") or str(uuid4())
    if get_rds_output(payload["id"]):
        payload["id"] = f"{payload['id']}-{uuid4().hex[:6]}"
    return {"output": save_rds_output(payload)}


@app.put("/api/rds/outputs/{output_id}")
async def update_rds_output(output_id: str, item: RDSOutput) -> dict[str, Any]:
    if not get_rds_output(output_id):
        raise HTTPException(status_code=404, detail="RDS output not found.")
    payload = item.model_dump()
    payload["id"] = output_id
    return {"output": save_rds_output(payload)}


@app.delete("/api/rds/outputs/{output_id}")
async def remove_rds_output(output_id: str) -> dict[str, Any]:
    if not delete_rds_output(output_id):
        raise HTTPException(status_code=404, detail="RDS output not found.")
    return {"deleted": True, "output_id": output_id}


@app.post("/api/rds/outputs/{output_id}/test")
async def test_rds_output(output_id: str) -> dict[str, Any]:
    import socket
    import asyncio
    from concurrent.futures import ThreadPoolExecutor
    item = get_rds_output(output_id)
    if not item:
        raise HTTPException(status_code=404, detail="RDS output not found.")
    if item["transport"] == "tcp":
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(item["host"], item["port"]), timeout=5.0
            )
            writer.close()
            await writer.wait_closed()
            return {"success": True, "transport": "tcp", "message": "TCP connection established. No encoder command was sent."}
        except (OSError, asyncio.TimeoutError) as exc:
            return {"success": False, "transport": "tcp", "message": str(exc)[:300]}
    if item["transport"] == "udp":
        try:
            loop = asyncio.get_running_loop()
            def resolve_target():
                return socket.getaddrinfo(item["host"], item["port"], type=socket.SOCK_DGRAM)
            await asyncio.wait_for(loop.run_in_executor(None, resolve_target), timeout=5.0)
            return {"success": True, "transport": "udp", "message": "Host and port resolved. UDP has no connection handshake, so receiver availability is not verified; no datagram was sent."}
        except (OSError, asyncio.TimeoutError) as exc:
            return {"success": False, "transport": "udp", "message": str(exc)[:300]}
    try:
        import serial
        def open_serial():
            connection = serial.Serial(item["serial_port"], item["baud_rate"], timeout=1, write_timeout=1)
            connection.close()
        await asyncio.wait_for(asyncio.get_running_loop().run_in_executor(None, open_serial), timeout=5.0)
        return {"success": True, "transport": "serial", "message": "Serial port opened successfully. No encoder command or data was sent."}
    except ImportError:
        return {"success": False, "transport": "serial", "message": "USB/Serial support is unavailable because pyserial is not installed."}
    except Exception as exc:
        return {"success": False, "transport": "serial", "message": str(exc)[:300]}


@app.get("/api/rds/{station_id}/preview")
async def preview_rds_profile(station_id: str) -> dict[str, Any]:
    profile = get_rds_profile(station_id)
    if not profile:
        raise HTTPException(status_code=404, detail="RDS profile not found")
    return {"station_id": station_id, "preview": {
        "region": profile["region"], "pi": profile["pi_code"],
        "ps": profile["ps_name"], "pty": profile["pty_code"],
        "radio_text": profile["radio_text"], "rt_plus_enabled": profile["rt_plus_enabled"],
        "tp": profile["tp"], "ta": profile["ta"], "ms": profile["ms"],
        "af_frequencies": profile["af_frequencies"],
        "transmission": "Preview only — no encoder is connected."
    }}


def scheduled_message_payload(item: ScheduledMessage, message_id: str | None = None) -> dict[str, Any]:
    return {
        "id": message_id or str(uuid4()),
        "name": item.name.strip(),
        "station_id": item.station_id,
        "artist": item.artist.strip(),
        "title": item.title.strip(),
        "album": item.album.strip(),
        "artwork_url": item.artwork_url.strip(),
        "starts_at": item.starts_at.isoformat(),
        "ends_at": item.ends_at.isoformat(),
        "enabled": item.enabled,
    }


@app.get("/api/messages")
async def messages() -> dict[str, Any]:
    values = list_scheduled_messages()
    return {"count": len(values), "messages": values}


@app.post("/api/messages", status_code=201)
async def create_message(item: ScheduledMessage) -> dict[str, Any]:
    if item.ends_at <= item.starts_at:
        raise HTTPException(status_code=422, detail="End time must be later than start time.")
    return {"message": save_scheduled_message(scheduled_message_payload(item))}


@app.put("/api/messages/{message_id}")
async def update_message(message_id: str, item: ScheduledMessage) -> dict[str, Any]:
    if not get_scheduled_message(message_id):
        raise HTTPException(status_code=404, detail="Scheduled message not found")
    if item.ends_at <= item.starts_at:
        raise HTTPException(status_code=422, detail="End time must be later than start time.")
    return {"message": save_scheduled_message(scheduled_message_payload(item, message_id))}


@app.delete("/api/messages/{message_id}", status_code=204)
async def remove_message(message_id: str) -> Response:
    if not delete_scheduled_message(message_id):
        raise HTTPException(status_code=404, detail="Scheduled message not found")
    return Response(status_code=204)


def live_override_payload(item: LiveOverride, override_id: str | None = None) -> dict[str, Any]:
    return {
        "id": override_id or str(uuid4()),
        "name": item.name.strip(),
        "station_id": item.station_id,
        "artist": item.artist.strip(),
        "title": item.title.strip(),
        "album": item.album.strip(),
        "artwork_url": item.artwork_url.strip(),
        "expires_at": item.expires_at.isoformat() if item.expires_at else None,
        "enabled": item.enabled,
    }


@app.get("/api/live-overrides")
async def live_overrides() -> dict[str, Any]:
    values = list_live_overrides()
    return {"count": len(values), "overrides": values}


@app.post("/api/live-overrides", status_code=201)
async def create_live_override(item: LiveOverride) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    if item.expires_at and item.expires_at <= now:
        raise HTTPException(status_code=422, detail="Expiry time must be in the future.")
    saved = save_live_override(live_override_payload(item))
    await dispatch_current_live_override(item.station_id)
    return {"override": saved}


@app.put("/api/live-overrides/{override_id}")
async def update_live_override(override_id: str, item: LiveOverride) -> dict[str, Any]:
    if not get_live_override(override_id):
        raise HTTPException(status_code=404, detail="Live override not found")
    if item.expires_at and item.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=422, detail="Expiry time must be in the future.")
    saved = save_live_override(live_override_payload(item, override_id))
    return {"override": saved}


@app.delete("/api/live-overrides/{override_id}", status_code=204)
async def remove_live_override(override_id: str) -> Response:
    existing = get_live_override(override_id)
    if not existing or not delete_live_override(override_id):
        raise HTTPException(status_code=404, detail="Live override not found")
    await dispatch_current_live_override(existing["station_id"])
    return Response(status_code=204)


@app.get("/api/outputs")
async def outputs() -> dict[str, Any]:
    items = list_outputs()
    return {"count": len(items), "outputs": items}


@app.post("/api/outputs", status_code=201)
async def create_output(item: OutputCreate) -> dict[str, Any]:
    if item.transport in {"icecast", "shoutcast"} and not item.server_password:
        raise HTTPException(status_code=422, detail="A streaming-server password is required.")
    payload = output_payload(item)
    if any(existing["id"] == payload["id"] for existing in list_outputs()):
        payload["id"] = f"{payload['id']}-{uuid4().hex[:6]}"
    saved = save_output(payload)
    saved.pop("server_password", None)
    saved["password_configured"] = bool(payload.get("server_password"))
    return {"output": saved}


@app.put("/api/outputs/{output_id}")
async def update_output(output_id: str, item: OutputCreate) -> dict[str, Any]:
    if not get_output(output_id):
        raise HTTPException(status_code=404, detail="Output not found")
    payload = output_payload(item, output_id)
    existing = get_output(output_id) or {}
    if item.transport in {"icecast", "shoutcast"} and not payload.get("server_password"):
        payload["server_password"] = existing.get("server_password", "")
    if item.transport in {"icecast", "shoutcast"} and not payload.get("server_password"):
        raise HTTPException(status_code=422, detail="A streaming-server password is required.")
    saved = save_output(payload)
    saved.pop("server_password", None)
    saved["password_configured"] = bool(payload.get("server_password"))
    return {"output": saved}


@app.delete("/api/outputs/{output_id}", status_code=204)
async def remove_output(output_id: str) -> Response:
    if not delete_output(output_id):
        raise HTTPException(status_code=404, detail="Output not found")
    return Response(status_code=204)


@app.post("/api/outputs/{output_id}/check")
async def check_output_connection(output_id: str) -> dict[str, Any]:
    destination = get_output(output_id)
    if not destination:
        raise HTTPException(status_code=404, detail="Output not found")
    if destination.get("transport") not in {"icecast", "shoutcast"}:
        raise HTTPException(status_code=400, detail="Connection checks are available only for Icecast and SHOUTcast outputs.")
    result = await check_streaming_server(destination)
    return {"output_id": output_id, **result}


@app.post("/api/outputs/{output_id}/test")
async def test_output(output_id: str) -> dict[str, Any]:
    destination = get_output(output_id)
    if not destination:
        raise HTTPException(status_code=404, detail="Output not found")
    sample = next((item for item in latest_stations if item.get("online")), None) or {
        "name": "Radio Metadata", "artist": "Test Artist", "title": "Radio Metadata Test",
        "album": "Test", "art": "", "duration": 180,
        "received_at": datetime.now(timezone.utc).isoformat(),
    }
    result = await deliver_output(destination, sample)
    record_output_log(destination, sample, result, datetime.now(timezone.utc).isoformat())
    return {"output_id": output_id, **result}


@app.get("/api/logs")
async def output_logs(
    limit: int = Query(default=100, ge=1, le=500),
    output_id: str | None = Query(default=None, max_length=120),
) -> dict[str, Any]:
    entries = get_output_logs(limit=limit, output_id=output_id)
    return {"count": len(entries), "logs": entries}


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


@app.delete("/api/history")
async def clear_history() -> dict[str, int]:
    deleted = clear_song_history()
    return {"deleted": deleted}


@app.get("/")
async def dashboard() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
)
    password: str = Field(min_length=12, max_length=256)


class ApplicationSettingsUpdate(BaseModel):
    application_name: str | None = Field(default=None, min_length=1, max_length=80)
    default_poll_interval_seconds: int | None = Field(default=None, ge=5, le=300)
    dashboard_refresh_seconds: int | None = Field(default=None, ge=10, le=300)

    @field_validator("application_name")
    @classmethod
    def normalize_application_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Application name cannot be blank.")
        return value


class InputCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    input_type: Literal["azuracast", "webhook", "http", "rss", "tcp", "file"] = "azuracast"
    base_url: HttpUrl | None = None
    request_method: Literal["GET", "POST"] = "GET"
    auth_type: Literal["none", "bearer", "basic"] = "none"
    auth_token: str = Field(default="", max_length=2048)
    auth_username: str = Field(default="", max_length=300)
    auth_password: str = Field(default="", max_length=2048)
    custom_headers: dict[str, str] = Field(default_factory=dict)
    tcp_host: str = Field(default="", max_length=253)
    tcp_port: int | None = Field(default=None, ge=1, le=65535)
    file_path: str = Field(default="", max_length=2048)
    file_format: Literal["json"] = "json"
    field_mapping: dict[str, str] = Field(default_factory=lambda: {"artist":"artist","title":"title","album":"album","art":"artwork_url"})
    station_shortcode: str = Field(default="", max_length=120)
    station_id: str = Field(default="", max_length=120)
    enabled: bool = True
    poll_interval_seconds: int = Field(default=15, ge=5, le=300)

    @model_validator(mode="after")
    def validate_connector(self) -> "InputCreate":
        if self.input_type == "azuracast":
            if self.base_url is None or not self.station_shortcode.strip():
                raise ValueError("AzuraCast inputs require a server URL and station shortcode.")
        elif self.input_type == "webhook":
            if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", self.station_id.strip()):
                raise ValueError("Webhook inputs require a station ID using letters, numbers, dots, underscores, or hyphens.")
        elif self.input_type == "tcp":
            if not self.tcp_host.strip() or self.tcp_port is None:
                raise ValueError("Generic TCP inputs require a host and port.")
            allowed = {"artist","title","album","art","duration","dj","listeners","next_title"}
            if set(self.field_mapping)-allowed or not self.field_mapping.get("title"):
                raise ValueError("Map a JSON field to Title; only supported metadata fields can be mapped.")
        elif self.input_type == "file":
            if not self.file_path.strip() or not Path(self.file_path).is_absolute():
                raise ValueError("File inputs require an absolute path.")
            allowed = {"artist","title","album","art","duration","dj","listeners","next_title"}
            if set(self.field_mapping)-allowed or not self.field_mapping.get("title"):
                raise ValueError("Map a JSON file field to Title; only supported metadata fields can be mapped.")
        else:
            if self.base_url is None or self.base_url.scheme not in {"http", "https"}:
                raise ValueError("HTTP and RSS inputs require an HTTP or HTTPS URL.")
            if self.input_type == "http":
                if self.auth_type == "bearer" and not self.auth_token.strip():
                    raise ValueError("Enter a bearer token.")
                if self.auth_type == "basic" and not self.auth_username.strip():
                    raise ValueError("Enter a basic-auth username.")
                if len(self.custom_headers) > 20 or any(not re.fullmatch(r"[A-Za-z0-9-]{1,100}", k) or len(v)>2000 for k,v in self.custom_headers.items()):
                    raise ValueError("Custom headers are invalid.")
            allowed = {"artist","title","album","art","duration","dj","listeners","next_title"}
            if set(self.field_mapping)-allowed or not self.field_mapping.get("title"):
                raise ValueError("Map a JSON or feed field to Title; only supported metadata fields can be mapped.")
        return self


class InputUpdate(InputCreate):
    pass


class WebhookMetadata(BaseModel):
    artist: str = Field(default="", max_length=300)
    title: str = Field(min_length=1, max_length=500)
    album: str = Field(default="", max_length=300)
    artwork_url: str = Field(default="", max_length=2048)
    duration: int | None = Field(default=None, ge=0, le=86400)
    is_live: bool = False
    dj: str | None = Field(default=None, max_length=200)
    listeners: int | None = Field(default=None, ge=0, le=10000000)
    next_title: str = Field(default="", max_length=500)
    played_at: datetime | None = None

    @field_validator("title")
    @classmethod
    def validate_webhook_title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Title cannot be blank.")
        return value.strip()

    @field_validator("artwork_url")
    @classmethod
    def validate_webhook_artwork(cls, value: str) -> str:
        value = value.strip()
        if value and (urlsplit(value).scheme not in {"http", "https"} or not urlsplit(value).hostname):
            raise ValueError("Artwork URL must use HTTP or HTTPS.")
        return value

    @field_validator("played_at")
    @classmethod
    def validate_webhook_timestamp(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("played_at must include a timezone.")
        return value


class ArtworkEntry(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    station_id: str = Field(default="*", min_length=1, max_length=120)
    artist_match: str = Field(default="", max_length=300)
    album_match: str = Field(default="", max_length=300)
    match_type: Literal["exact", "contains"] = "exact"
    artwork_url: str = Field(min_length=8, max_length=2048)
    priority: int = Field(default=100, ge=0, le=10000)
    replace_existing: bool = False
    enabled: bool = True

    @field_validator("station_id")
    @classmethod
    def validate_artwork_station(cls, value: str) -> str:
        if value != "*" and not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("artist_match", "album_match")
    @classmethod
    def normalize_artwork_match(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_artwork_match_fields(self) -> "ArtworkEntry":
        if not self.artist_match and not self.album_match:
            raise ValueError("Enter an artist match, an album match, or both.")
        parsed = urlsplit(self.artwork_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Artwork URL must be an absolute HTTP or HTTPS URL.")
        if parsed.username or parsed.password:
            raise ValueError("Artwork URL cannot contain embedded credentials.")
        self.name = self.name.strip()
        self.artwork_url = self.artwork_url.strip()
        return self


class ArtworkPreview(BaseModel):
    station_id: str = "preview"
    metadata: dict[str, Any]


class RDSProfile(BaseModel):
    station_name: str = Field(min_length=1, max_length=100)
    region: Literal["rds", "rbds"] = "rbds"
    pi_code: str = Field(default="0000", pattern=r"^[0-9A-Fa-f]{4}$")
    ps_name: str = Field(default="RADIO", min_length=1, max_length=8)
    pty_code: int = Field(default=0, ge=0, le=31)
    radio_text: str = Field(default="", max_length=64)
    rt_plus_enabled: bool = False
    tp: bool = False
    ta: bool = False
    ms: bool = True
    af_frequencies: list[float] = Field(default_factory=list, max_length=25)
    enabled: bool = False

    @field_validator("ps_name")
    @classmethod
    def normalize_ps(cls, value: str) -> str:
        value = value.upper()
        if not value.isascii() or any(ord(char) < 32 for char in value):
            raise ValueError("PS must contain printable ASCII characters only")
        return value.ljust(8)

    @field_validator("pi_code")
    @classmethod
    def normalize_pi(cls, value: str) -> str:
        return value.upper()

    @field_validator("radio_text")
    @classmethod
    def validate_radio_text(cls, value: str) -> str:
        if not value.isascii() or any(ord(char) < 32 and char not in "\\r\\n\\t" for char in value):
            raise ValueError("RadioText must contain printable ASCII characters")
        return value

    @field_validator("af_frequencies")
    @classmethod
    def validate_af(cls, values: list[float]) -> list[float]:
        if any(not 87.5 <= value <= 108.0 for value in values):
            raise ValueError("AF frequencies must be between 87.5 and 108.0 MHz")
        if len(set(values)) != len(values):
            raise ValueError("AF frequencies must not contain duplicates")
        return values


class RDSOutput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    connection_type: Literal["ethernet", "serial_rs232", "usb", "builtin"] | None = None
    transport: Literal["tcp", "udp", "serial"] = "tcp"
    host: str = Field(default="", max_length=253)
    port: int | None = Field(default=None, ge=1, le=65535)
    serial_port: str = Field(default="", max_length=255)
    baud_rate: int = Field(default=9600, ge=300, le=921600)
    enabled: bool = False

    @model_validator(mode="after")
    def validate_transport(self) -> "RDSOutput":
        if self.connection_type is None:
            self.connection_type = "serial_rs232" if self.transport == "serial" else "ethernet"
        if self.connection_type == "ethernet" and self.transport not in {"tcp", "udp"}:
            raise ValueError("Ethernet connections require TCP or UDP.")
        if self.connection_type in {"serial_rs232", "usb"} and self.transport != "serial":
            raise ValueError("RS-232 and USB connections require a serial interface.")
        if self.transport in {"tcp", "udp"}:
            if not self.host.strip() or self.port is None:
                raise ValueError("Network connections require a host and port.")
        elif not self.serial_port.strip():
            raise ValueError("Serial and USB connections require a device path.")
        return self


class ScheduledMessage(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    station_id: str = Field(default="*", min_length=1, max_length=120)
    artist: str = Field(default="", max_length=300)
    title: str = Field(min_length=1, max_length=500)
    album: str = Field(default="", max_length=300)
    artwork_url: str = Field(default="", max_length=2048)
    starts_at: datetime
    ends_at: datetime
    enabled: bool = True

    @field_validator("station_id")
    @classmethod
    def validate_station_id(cls, value: str) -> str:
        if value != "*" and not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Schedule times must include a timezone.")
        return value.astimezone(timezone.utc)



class LiveOverride(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    station_id: str = Field(default="*", min_length=1, max_length=120)
    artist: str = Field(default="", max_length=300)
    title: str = Field(min_length=1, max_length=500)
    album: str = Field(default="", max_length=300)
    artwork_url: str = Field(default="", max_length=2048)
    expires_at: datetime | None = None
    enabled: bool = True

    @field_validator("station_id")
    @classmethod
    def validate_override_station_id(cls, value: str) -> str:
        if value != "*" and not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("expires_at")
    @classmethod
    def require_override_expiry_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None:
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("Expiry time must include a timezone.")
            return value.astimezone(timezone.utc)
        return value


class MergeProfile(BaseModel):
    station_id: str = Field(min_length=1, max_length=120)
    source_ids: list[str] = Field(default_factory=list, max_length=50)
    priorities: dict[str, list[str]] = Field(default_factory=dict)
    fallback: dict[str, str] = Field(default_factory=dict)

    @field_validator("station_id")
    @classmethod
    def validate_merge_station_id(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("source_ids")
    @classmethod
    def validate_merge_source_ids(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("Merge source IDs must be unique.")
        if any(not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", source_id) for source_id in value):
            raise ValueError("Source IDs may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("priorities")
    @classmethod
    def validate_merge_priorities(cls, value: dict[str, list[str]]) -> dict[str, list[str]]:
        unknown = set(value) - set(MERGE_FIELDS)
        if unknown:
            raise ValueError("Unsupported merge fields: " + ", ".join(sorted(unknown)))
        for field, ids in value.items():
            if len(ids) > 50 or len(set(ids)) != len(ids):
                raise ValueError(f"Priority list for {field} must have unique source IDs.")
            if any(not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", source_id) for source_id in ids):
                raise ValueError("Source IDs may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("fallback")
    @classmethod
    def validate_merge_fallback(cls, value: dict[str, str]) -> dict[str, str]:
        unknown = set(value) - set(MERGE_FIELDS)
        if unknown:
            raise ValueError("Unsupported fallback fields: " + ", ".join(sorted(unknown)))
        if any(len(item) > 1000 for item in value.values()):
            raise ValueError("Fallback values cannot exceed 1000 characters.")
        return value


class InputSchedule(BaseModel):
    station_id: str = Field(min_length=1, max_length=120)
    input_id: str = Field(min_length=1, max_length=120)
    days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6], min_length=1, max_length=7)
    start_time: str
    end_time: str
    timezone: str = Field(default="UTC", min_length=1, max_length=100)
    priority: int = Field(default=100, ge=0, le=10000)
    enabled: bool = True

    @field_validator("station_id", "input_id")
    @classmethod
    def validate_schedule_ids(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("IDs may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("days")
    @classmethod
    def validate_schedule_days(cls, values: list[int]) -> list[int]:
        if len(set(values)) != len(values) or any(day < 0 or day > 6 for day in values):
            raise ValueError("Days must be unique values from 0 (Monday) through 6 (Sunday).")
        return values

    @field_validator("start_time", "end_time")
    @classmethod
    def validate_schedule_time(cls, value: str) -> str:
        try:
            parsed = datetime.strptime(value, "%H:%M")
        except ValueError as exc:
            raise ValueError("Times must use 24-hour HH:MM format.") from exc
        return parsed.strftime("%H:%M")

    @field_validator("timezone")
    @classmethod
    def validate_schedule_timezone(cls, value: str) -> str:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Use a valid IANA time-zone name, such as America/Chicago.") from exc
        return value

class DataRule(BaseModel):
    station_id: str = Field(default="*", min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=100)
    field: str
    action: str
    find_text: str = Field(default="", max_length=500)
    replace_text: str = Field(default="", max_length=500)
    value: str = Field(default="", max_length=1000)
    max_length: int = Field(default=0, ge=0, le=1000)
    priority: int = Field(default=100, ge=0, le=10000)
    enabled: bool = True

    @field_validator("station_id")
    @classmethod
    def validate_rule_station(cls, value: str) -> str:
        if value != "*" and not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", value):
            raise ValueError("Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
        return value

    @field_validator("field")
    @classmethod
    def validate_rule_field(cls, value: str) -> str:
        if value not in RULE_FIELDS:
            raise ValueError("Unsupported metadata field.")
        return value

    @field_validator("action")
    @classmethod
    def validate_rule_action(cls, value: str) -> str:
        if value not in RULE_ACTIONS:
            raise ValueError("Unsupported data rule action.")
        return value


class DataRulePreview(BaseModel):
    station_id: str = "preview"
    metadata: dict[str, Any]


class OutputCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    transport: Literal["http", "tcp", "udp", "icecast", "shoutcast"] = "http"
    method: Literal["GET", "POST"] = "POST"
    url: str = Field(default="", max_length=2048)
    server_url: str = Field(default="", max_length=2048)
    host: str = Field(default="", max_length=253)
    port: int | None = Field(default=None, ge=1, le=65535)
    append_newline: bool = True
    server_username: str = Field(default="admin", max_length=300)
    server_password: str = Field(default="", max_length=2048)
    mount: str = Field(default="", max_length=255)
    stream_id: int = Field(default=1, ge=1, le=10000)
    content_type: Literal["application/json", "text/plain", "application/x-www-form-urlencoded"] = "application/json"
    payload_template: str = Field(default=DEFAULT_TEMPLATE, max_length=20000)
    enabled: bool = True

    @model_validator(mode="after")
    def validate_destination(self) -> "OutputCreate":
        if self.transport in {"icecast", "shoutcast"}:
            self.url = self.server_url.strip()
        if self.transport in {"http", "icecast", "shoutcast"}:
            parsed = urlsplit(self.url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError("HTTP and streaming-server URLs must be absolute HTTP or HTTPS URLs.")
            if parsed.username or parsed.password or parsed.query or parsed.fragment:
                raise ValueError("Server URL must not contain credentials, query parameters, or a fragment.")
            if self.transport == "icecast" and not self.mount.strip().startswith("/"):
                raise ValueError("Icecast mountpoint must begin with /.")
        elif not self.host.strip() or self.port is None:
            raise ValueError("TCP and UDP outputs require a host and port.")
        return self


def output_payload(item: OutputCreate, output_id: str | None = None) -> dict[str, Any]:
    safe_id = output_id or re.sub(r"[^a-z0-9]+", "-", item.name.lower()).strip("-") or str(uuid4())
    return {
        "id": safe_id, "name": item.name.strip(), "transport": item.transport,
        "method": item.method, "url": item.url.strip(), "host": item.host.strip(),
        "port": item.port, "append_newline": item.append_newline,
        "server_username": item.server_username.strip(), "server_password": item.server_password,
        "mount": item.mount.strip(), "stream_id": item.stream_id,
        "content_type": item.content_type, "payload_template": item.payload_template,
        "enabled": item.enabled,
    }


def input_payload(
    item: InputCreate, input_id: str | None = None, webhook_secret_hash: str | None = None,
) -> dict[str, Any]:
    safe_id = input_id or re.sub(r"[^a-z0-9]+", "-", item.name.lower()).strip("-") or str(uuid4())
    return {
        "id": safe_id,
        "name": item.name.strip(),
        "input_type": item.input_type,
        "base_url": (f"tcp://{item.tcp_host.strip()}:{item.tcp_port}" if item.input_type == "tcp" else item.file_path.strip() if item.input_type == "file" else str(item.base_url).rstrip("/") if item.base_url else ""),
        "station_shortcode": item.station_shortcode.strip(),
        "station_id": item.station_id.strip(),
        "webhook_secret_hash": webhook_secret_hash,
        "input_config": json.dumps({"request_method":item.request_method,"auth_type":item.auth_type,"auth_token":item.auth_token,"auth_username":item.auth_username,"auth_password":item.auth_password,"custom_headers":item.custom_headers,"tcp_host":item.tcp_host,"tcp_port":item.tcp_port,"file_path":item.file_path,"file_format":item.file_format,"field_mapping":item.field_mapping}),
        "enabled": item.enabled,
        "poll_interval_seconds": item.poll_interval_seconds,
    }


async def dispatch_current_live_override(station_id: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    for station in latest_stations:
        key = str(station.get("station_id") or station.get("id") or "")
        if station_id != "*" and station_id not in {key, str(station.get("id") or "")}:
            continue
        active = get_active_live_override(key, now)
        state = f"{active['id']}:{active['updated_at']}" if active else None
        last_live_override_state[key] = state
        await dispatch_metadata(station)


async def dispatch_metadata(metadata: dict[str, Any]) -> None:
    station_key = str(metadata.get("station_id") or metadata.get("id") or "")
    now = datetime.now(timezone.utc).isoformat()
    override = get_active_live_override(station_key, now)
    if override:
        metadata = {
            **metadata,
            "artist": override["artist"],
            "title": override["title"],
            "album": override["album"],
            "art": override["artwork_url"],
            "live_override_id": override["id"],
            "live_override_name": override["name"],
            "metadata_override": "live",
        }
    else:
        active = get_active_scheduled_message(station_key, now)
        if active:
            metadata = {
                **metadata,
                "artist": active["artist"],
                "title": active["title"],
                "album": active["album"],
                "art": active["artwork_url"],
                "scheduled_message_id": active["id"],
                "scheduled_message_name": active["name"],
                "metadata_override": "scheduled",
            }
    metadata = apply_artwork(metadata, list_artwork_entries())
    metadata, accepted, applied_rules = apply_data_rules(metadata, list_data_rules(station_key or "*"), station_key or "*")
    if not accepted:
        logger.info("Metadata filtered by data rule(s): %s", ", ".join(applied_rules))
        return
    if applied_rules:
        metadata["applied_rule_ids"] = applied_rules
    destinations = [item for item in list_outputs(include_secrets=True) if item["enabled"]]
    if not destinations:
        return
    results = await asyncio.gather(
        *(deliver_output(destination, metadata) for destination in destinations),
        return_exceptions=True,
    )
    for destination, result in zip(destinations, results):
        if isinstance(result, Exception):
            result = {"success": False, "status_code": None, "message": str(result)[:500]}
        record_output_log(destination, metadata, result, datetime.now(timezone.utc).isoformat())
        if result["success"]:
            logger.info("Output %s delivered metadata via %s: %s", destination["name"], str(destination.get("transport") or "http").upper(), result["message"])
        else:
            logger.warning("Output %s failed: %s", destination["name"], result["message"])



def _read_json_path(data: Any, path: str) -> Any:
    value = data
    for part in path.split("."):
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return None
    return value


async def read_http_input(client: httpx.AsyncClient, source: dict[str, Any], *, record_history: bool = True) -> dict[str, Any]:
    config = json.loads(source.get("input_config") or "{}")
    headers = {"Accept": "application/json", **config.get("custom_headers", {})}
    auth = None
    if config.get("auth_type") == "bearer":
        headers["Authorization"] = "Bearer " + config.get("auth_token", "")
    elif config.get("auth_type") == "basic":
        auth = (config.get("auth_username", ""), config.get("auth_password", ""))
    result = {"id": source["id"], "name": source["name"], "shortcode": source["id"], "input_type": "http", "online": False}
    try:
        method = config.get("request_method", "GET")
        response = await client.request(method, source["base_url"], headers=headers, auth=auth, json={} if method == "POST" else None)
        response.raise_for_status()
        if len(response.content) > 262144:
            raise ValueError("Metadata response exceeds 256 KiB.")
        data = response.json()
        mapping = config.get("field_mapping", {})
        values = {key: _read_json_path(data, path) for key, path in mapping.items()}
        title = str(values.get("title") or "").strip()
        if not title:
            raise ValueError("Mapped Title field is empty or missing.")
        result.update({"online": True, "title": title, "artist": str(values.get("artist") or ""), "album": str(values.get("album") or ""), "art": str(values.get("art") or ""), "duration": values.get("duration"), "dj": values.get("dj"), "listeners": values.get("listeners"), "next_title": str(values.get("next_title") or ""), "received_at": datetime.now(timezone.utc).isoformat()})
        if record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        result["error"] = str(exc)
    return result


async def read_rss_input(client: httpx.AsyncClient, source: dict[str, Any], *, record_history: bool = True) -> dict[str, Any]:
    config = json.loads(source.get("input_config") or "{}")
    result = {"id": source["id"], "name": source["name"], "shortcode": source["id"], "input_type": "rss", "online": False}
    try:
        response = await client.get(source["base_url"], headers={"Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"})
        response.raise_for_status()
        if len(response.content) > 262144:
            raise ValueError("RSS response exceeds 256 KiB.")
        root = ET.fromstring(response.content)
        entries = [node for node in root.iter() if node.tag.rsplit("}", 1)[-1].lower() in {"item", "entry"}]
        if not entries:
            raise ValueError("The feed contains no RSS items or Atom entries.")
        entry = entries[0]
        fields = {}
        for node in list(entry):
            name = node.tag.rsplit("}", 1)[-1].lower()
            value = "".join(node.itertext()).strip()
            if value and name not in fields:
                fields[name] = value
        mapping = config.get("field_mapping") or {"title": "title"}
        values = {key: fields.get(str(path).rsplit(".", 1)[-1].lower(), "") for key, path in mapping.items()}
        title = str(values.get("title") or "").strip()
        if not title:
            raise ValueError("Mapped RSS Title field is empty or missing.")
        result.update({
            "online": True, "title": title, "artist": str(values.get("artist") or ""),
            "album": str(values.get("album") or ""), "art": str(values.get("art") or ""),
            "duration": values.get("duration"), "dj": values.get("dj"),
            "listeners": values.get("listeners"), "next_title": str(values.get("next_title") or ""),
            "received_at": datetime.now(timezone.utc).isoformat(),
        })
        if record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (httpx.HTTPError, ET.ParseError, ValueError, TypeError) as exc:
        result["error"] = str(exc)
    return result


async def read_tcp_input(source: dict[str, Any], *, record_history: bool = True) -> dict[str, Any]:
    config = json.loads(source.get("input_config") or "{}")
    host, port = str(config.get("tcp_host") or ""), int(config.get("tcp_port") or 0)
    result = {"id": source["id"], "name": source["name"], "shortcode": source["id"], "input_type": "tcp", "online": False}
    writer = None
    try:
        if not host or not 1 <= port <= 65535:
            raise ValueError("TCP host or port is not configured.")
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port, limit=262145), timeout=4.0)
        line = await asyncio.wait_for(reader.readline(), timeout=4.0)
        if not line:
            raise ValueError("TCP peer closed the connection without sending metadata.")
        if len(line) > 262144:
            raise ValueError("TCP metadata line exceeds 256 KiB.")
        data = json.loads(line.decode("utf-8-sig").strip())
        if not isinstance(data, dict):
            raise ValueError("TCP metadata message must be a JSON object.")
        mapping = config.get("field_mapping", {})
        values = {key: _read_json_path(data, path) for key, path in mapping.items()}
        title = str(values.get("title") or "").strip()
        if not title:
            raise ValueError("Mapped TCP Title field is empty or missing.")
        result.update({
            "online": True, "title": title, "artist": str(values.get("artist") or ""),
            "album": str(values.get("album") or ""), "art": str(values.get("art") or ""),
            "duration": values.get("duration"), "dj": values.get("dj"),
            "listeners": values.get("listeners"), "next_title": str(values.get("next_title") or ""),
            "received_at": datetime.now(timezone.utc).isoformat(),
        })
        if record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (OSError, asyncio.TimeoutError, ValueError, TypeError, json.JSONDecodeError) as exc:
        result["error"] = str(exc) or "TCP metadata connection failed."
    finally:
        if writer is not None:
            writer.close()
            with suppress(Exception):
                await writer.wait_closed()
    return result


async def read_file_input(source: dict[str, Any], *, record_history: bool = True) -> dict[str, Any]:
    config = json.loads(source.get("input_config") or "{}")
    path = str(config.get("file_path") or source.get("base_url") or "")
    result = {"id": source["id"], "name": source["name"], "shortcode": source["id"], "input_type": "file", "online": False}
    try:
        if not path or not Path(path).is_absolute():
            raise ValueError("An absolute metadata file path is required.")
        content = await asyncio.to_thread(Path(path).read_bytes)
        if len(content) > 262144:
            raise ValueError("Metadata file exceeds 256 KiB.")
        data = json.loads(content.decode("utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("Metadata file must contain a JSON object.")
        mapping = config.get("field_mapping", {})
        values = {key: _read_json_path(data, field_path) for key, field_path in mapping.items()}
        title = str(values.get("title") or "").strip()
        if not title:
            raise ValueError("Mapped file Title field is empty or missing.")
        result.update({
            "online": True, "title": title, "artist": str(values.get("artist") or ""),
            "album": str(values.get("album") or ""), "art": str(values.get("art") or ""),
            "duration": values.get("duration"), "dj": values.get("dj"),
            "listeners": values.get("listeners"), "next_title": str(values.get("next_title") or ""),
            "received_at": datetime.now(timezone.utc).isoformat(),
        })
        if record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (OSError, UnicodeDecodeError, ValueError, TypeError, json.JSONDecodeError) as exc:
        result["error"] = str(exc)
    return result


async def read_station(client: httpx.AsyncClient, source: dict[str, Any], *, record_history: bool = True) -> dict[str, Any]:
    if source.get("input_type") == "http":
        return await read_http_input(client, source, record_history=record_history)
    if source.get("input_type") == "rss":
        return await read_rss_input(client, source, record_history=record_history)
    if source.get("input_type") == "tcp":
        return await read_tcp_input(source, record_history=record_history)
    if source.get("input_type") == "file":
        return await read_file_input(source, record_history=record_history)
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
        if result["online"] and record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
        result["error"] = str(exc)
    return result


async def poll_sources(due_only: bool = False) -> list[dict[str, Any]]:
    global latest_stations, last_polled
    async with poll_lock:
        all_enabled_inputs = [item for item in list_inputs() if item["enabled"]]
        sources = [item for item in all_enabled_inputs if item["input_type"] in {"azuracast", "http", "rss", "tcp", "file"}]
        active_ids = {item["id"] for item in all_enabled_inputs}
        latest_by_id = {item["id"]: item for item in latest_stations if item["id"] in active_ids}
        now = asyncio.get_running_loop().time()
        if due_only:
            sources_to_read = [item for item in sources if now - last_polled.get(item["id"], 0) >= item["poll_interval_seconds"]]
        else:
            sources_to_read = sources
        changed_ids: set[str] = set()
        if sources_to_read:
            timeout = httpx.Timeout(8.0, connect=4.0)
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                # Public input listings deliberately omit connector secrets. Load the
                # private configuration only for the internal polling operation.
                configured_sources = [
                    {**item, **(get_input(item["id"]) or {})}
                    for item in sources_to_read
                ]
                values = await asyncio.gather(*(read_station(client, item) for item in configured_sources))
            for item, value in zip(sources_to_read, values):
                if value.get("metadata_changed") and value.get("online"):
                    changed_ids.add(value["id"])
                latest_by_id[item["id"]] = value
                last_polled[item["id"]] = now
        latest_stations = [latest_by_id[item["id"]] for item in all_enabled_inputs if item["id"] in latest_by_id]
        if changed_ids:
            all_schedules = list_input_schedules()
            scheduled_source_ids = {item["input_id"] for item in all_schedules if item["enabled"]}
            scheduled_station_ids = {item["station_id"] for item in all_schedules if item["enabled"]}
            handled_sources: set[str] = set(scheduled_source_ids)
            profiles = list_merge_profiles()
            for profile in profiles:
                priorities = profile.get("priorities") or {}
                configured_ids = set(profile.get("source_ids") or [])
                if not configured_ids:
                    configured_ids = {source_id for ids in priorities.values() for source_id in ids}
                if not configured_ids:
                    configured_ids = {item["id"] for item in sources}
                affected = changed_ids & configured_ids
                if not affected:
                    continue
                merge_sources = [item for item in latest_stations if item["id"] in configured_ids]
                if not merge_sources:
                    continue
                merged = merge_metadata(merge_sources, priorities, profile.get("fallback") or {})
                merged["id"] = profile["station_id"]
                merged["name"] = next((item["name"] for item in merge_sources if item["id"] == profile["station_id"]), profile["station_id"])
                merged["shortcode"] = next((item["shortcode"] for item in merge_sources if item["id"] == profile["station_id"]), profile["station_id"])
                merged["online"] = any(item.get("online") for item in merge_sources)
                await dispatch_metadata(merged)
                handled_sources.update(affected)
            for source_id in changed_ids - handled_sources:
                source = next((item for item in latest_stations if item["id"] == source_id), None)
                if source:
                    await dispatch_metadata(source)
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


def resolve_scheduled_station(station_id: str, now: datetime | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    configured = list_input_schedules(station_id)
    source_map = {item["id"]: item for item in latest_stations}
    resolution = resolve_input_schedule(configured, source_map, now)
    selected = source_map.get(str(resolution.get("selected_input_id") or ""))
    if not selected:
        return resolution, {}
    station = {
        **selected,
        "id": station_id,
        "name": station_id,
        "shortcode": station_id,
        "scheduled_input_id": selected["id"],
        "scheduled_input_name": selected.get("name", selected["id"]),
    }
    return resolution, station


async def input_schedule_loop() -> None:
    global last_input_schedule_state
    while True:
        try:
            station_ids = sorted({item["station_id"] for item in list_input_schedules()})
            current_ids: set[str] = set()
            now = datetime.now(timezone.utc)
            for station_id in station_ids:
                resolution, station = resolve_scheduled_station(station_id, now)
                selected_id = resolution.get("selected_input_id")
                signature = "|".join(str(station.get(key) or "") for key in ("artist", "title", "album", "art")) if station else ""
                state = f"{resolution.get('selected_schedule_id')}:{selected_id}:{signature}" if selected_id else None
                previous = last_input_schedule_state.get(station_id)
                last_input_schedule_state[station_id] = state
                current_ids.add(station_id)
                if state != previous and station:
                    await dispatch_metadata(station)
            for station_id in set(last_input_schedule_state) - current_ids:
                last_input_schedule_state.pop(station_id, None)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Input scheduling loop failed")
        await asyncio.sleep(1)


async def scheduled_message_loop() -> None:
    global last_scheduled_state
    while True:
        try:
            now = datetime.now(timezone.utc).isoformat()
            active_ids: set[str] = set()
            for station in latest_stations:
                station_id = str(station.get("station_id") or station.get("id") or "")
                if not station_id:
                    continue
                live_override = get_active_live_override(station_id, now)
                live_state = f"{live_override['id']}:{live_override['updated_at']}" if live_override else None
                previous_live_state = last_live_override_state.get(station_id)
                last_live_override_state[station_id] = live_state
                if live_state != previous_live_state and (live_state is not None or previous_live_state is not None):
                    await dispatch_metadata(station)
                active = get_active_scheduled_message(station_id, now)
                state = f"{active['id']}:{active['updated_at']}" if active else None
                previous = last_scheduled_state.get(station_id)
                last_scheduled_state[station_id] = state
                active_ids.add(station_id)
                if state != previous and (state is not None or previous is not None):
                    await dispatch_metadata(station)
            for station_id in set(last_scheduled_state) - active_ids:
                last_scheduled_state.pop(station_id, None)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Scheduled message processing failed")
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(_: FastAPI):
    global poll_task
    initialize_database()
    poll_task = asyncio.create_task(polling_loop(), name="radio-metadata-poller")
    schedule_task = asyncio.create_task(scheduled_message_loop(), name="radio-metadata-scheduler")
    input_schedule_task = asyncio.create_task(input_schedule_loop(), name="radio-metadata-input-scheduler")
    yield
    schedule_task.cancel()
    with suppress(asyncio.CancelledError):
        await schedule_task
    input_schedule_task.cancel()
    with suppress(asyncio.CancelledError):
        await input_schedule_task
    if poll_task:
        poll_task.cancel()
        with suppress(asyncio.CancelledError):
            await poll_task


app = FastAPI(
    title="Radio Metadata",
    description="Radio metadata management and integration API.",
    version=__version__,
    lifespan=lifespan,
)



@app.get("/api/settings")
async def application_settings() -> dict[str, Any]:
    return {"settings": get_application_settings()}


@app.put("/api/settings")
async def update_application_settings(item: ApplicationSettingsUpdate) -> dict[str, Any]:
    payload = item.model_dump(exclude_unset=True, exclude_none=True)
    if not payload:
        raise HTTPException(status_code=400, detail="No settings were provided.")
    settings = save_application_settings(payload)
    return {"settings": settings, "message": "Application settings saved."}


@app.get("/api/update")
async def check_update() -> dict[str, Any]:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=15.0, headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}) as client:
                response = await client.get(f"https://api.github.com/repos/{GITHUB_REPO}/commits/main")
                response.raise_for_status()
                latest = response.json()
            local = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5, check=True).stdout.strip()
            latest_sha = latest["sha"]
            return {"current_version": app.version, "current_commit": local[:7], "latest_commit": latest_sha[:7], "update_available": local != latest_sha, "checked_at": datetime.now(timezone.utc).isoformat()}
        except (httpx.HTTPError, KeyError, OSError, subprocess.SubprocessError) as exc:
            last_error = exc
            if attempt < 2:
                await asyncio.sleep(1.5 * (attempt + 1))
    raise HTTPException(status_code=503, detail=f"Unable to check GitHub after 3 attempts: {last_error}") from last_error


def write_update_status(state: str, message: str) -> None:
    UPDATE_STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {"state": state, "message": message, "updated_at": datetime.now(timezone.utc).isoformat()}
    temporary = UPDATE_STATUS_FILE.with_name(UPDATE_STATUS_FILE.name + ".tmp")
    temporary.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(temporary, UPDATE_STATUS_FILE)


@app.get("/api/update/status")
async def update_status() -> dict[str, Any]:
    if not UPDATE_STATUS_FILE.exists():
        return {"state": "idle", "message": "No update has been run yet."}
    try:
        result = json.loads(UPDATE_STATUS_FILE.read_text(encoding="utf-8"))
        if result.get("state") not in {"idle", "starting", "running", "success", "failed"}:
            return {"state": "unknown", "message": "The updater returned an unrecognized status."}
        return result
    except (OSError, ValueError):
        return {"state": "unknown", "message": "Update status is temporarily unavailable."}


@app.post("/api/update")
async def start_update() -> dict[str, str]:
    async with update_lock:
        status = await update_status()
        if status.get("state") in {"starting", "running"}:
            raise HTTPException(status_code=409, detail="An update is already running.")
        helper = "/usr/local/sbin/radio-metadata-update"
        if not Path(helper).is_file():
            raise HTTPException(status_code=503, detail="Updater is not installed. Re-run the latest installer first.")
        write_update_status("starting", "Preparing the update service.")
        try:
            result = subprocess.run(
                ["sudo", "-n", helper],
                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                timeout=12, check=False,
            )
            if result.returncode != 0:
                detail = (result.stderr or result.stdout or "The updater could not be launched.").strip()[-1000:]
                write_update_status("failed", f"Unable to launch updater: {detail}")
                raise HTTPException(status_code=503, detail=f"Unable to launch updater: {detail}")
        except subprocess.TimeoutExpired as exc:
            write_update_status("failed", "The updater launch command timed out. No update was confirmed.")
            raise HTTPException(status_code=503, detail="The updater launch command timed out.") from exc
        except OSError as exc:
            write_update_status("failed", f"Unable to launch updater: {exc}")
            raise HTTPException(status_code=503, detail=f"Unable to launch updater: {exc}") from exc
        return {"status": "started", "message": "Update service accepted the job. Monitoring will continue through the restart."}


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "application": "radio-metadata", "version": app.version}


@app.get("/api/inputs")
async def inputs() -> dict[str, Any]:
    items = list_inputs()
    return {"count": len(items), "inputs": items}


async def run_input_connection_test(source: dict[str, Any]) -> dict[str, Any]:
    """Test an input without saving it or adding a song-history entry."""
    timeout = httpx.Timeout(8.0, connect=4.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        result = await read_station(client, source, record_history=False)
    summary = {"name": source["name"], "base_url": source["base_url"], "station_shortcode": source["station_shortcode"], "input_type": source["input_type"]}
    if result.get("error"):
        return {"success": False, "online": False, "input": summary, "error": result["error"]}
    return {
        "success": bool(result.get("online")),
        "online": bool(result.get("online")),
        "input": summary,
        "metadata": {key: result.get(key) for key in ("artist", "title", "album", "art", "is_live", "dj", "listeners", "next_title")},
        "checked_at": result.get("received_at"),
        "message": "Connection successful; station metadata was received." if result.get("online") else "The API responded, but the station reports that it is offline.",
    }


@app.post("/api/inputs/test")
async def test_input_connection(item: InputCreate) -> dict[str, Any]:
    source = input_payload(item)
    source["id"] = "connection-test"
    return await run_input_connection_test(source)


@app.post("/api/inputs/{input_id}/test")
async def test_saved_input_connection(input_id: str) -> dict[str, Any]:
    from app.database import get_input
    source = get_input(input_id)
    if not source:
        raise HTTPException(status_code=404, detail="Input not found")
    return await run_input_connection_test(source)


@app.post("/api/inputs", status_code=201)
async def create_input(item: InputCreate) -> dict[str, Any]:
    payload = input_payload(item)
    if any(existing["id"] == payload["id"] for existing in list_inputs()):
        payload["id"] = f"{payload['id']}-{uuid4().hex[:6]}"
    response: dict[str, Any] = {"input": None}
    if item.input_type == "webhook":
        token = secrets.token_urlsafe(32)
        payload["webhook_secret_hash"] = hashlib.sha256(token.encode("utf-8")).hexdigest()
        response["webhook_token"] = token
        response["webhook_url"] = f"/api/webhooks/{payload['id']}"
    response["input"] = save_input(payload)
    return response


@app.put("/api/inputs/{input_id}")
async def update_input(input_id: str, item: InputUpdate) -> dict[str, Any]:
    from app.database import get_input
    existing = get_input(input_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Input not found")
    payload = input_payload(item, input_id)
    if item.input_type == "http" and existing.get("input_config"):
        previous_config = json.loads(existing["input_config"] or "{}")
        next_config = json.loads(payload["input_config"])
        if item.auth_type == previous_config.get("auth_type"):
            for secret in ("auth_token", "auth_username", "auth_password"):
                if not next_config.get(secret) and previous_config.get(secret):
                    next_config[secret] = previous_config[secret]
        payload["input_config"] = json.dumps(next_config)
    return {"input": save_input(payload)}


@app.post("/api/inputs/{input_id}/rotate-secret")
async def rotate_webhook_secret(input_id: str) -> dict[str, Any]:
    source = get_webhook_input(input_id)
    if not source:
        raise HTTPException(status_code=404, detail="Webhook input not found")
    token = secrets.token_urlsafe(32)
    from app.database import save_input as persist_input
    existing = next((item for item in list_inputs() if item["id"] == input_id), None)
    if not existing:
        raise HTTPException(status_code=404, detail="Input not found")
    payload = {**existing, "webhook_secret_hash": hashlib.sha256(token.encode("utf-8")).hexdigest()}
    saved = persist_input(payload)
    return {"input": saved, "webhook_token": token, "webhook_url": f"/api/webhooks/{input_id}"}


@app.post("/api/webhooks/{input_id}")
async def receive_webhook(input_id: str, request: Request) -> dict[str, Any]:
    source = get_webhook_input(input_id)
    if not source or not source["enabled"]:
        raise HTTPException(status_code=404, detail="Webhook input not found or disabled")
    supplied = request.headers.get("x-radio-metadata-token", "")
    authorization = request.headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    expected = source.get("webhook_secret_hash") or ""
    actual = hashlib.sha256(supplied.encode("utf-8")).hexdigest() if supplied else ""
    if not supplied or not hmac.compare_digest(actual, expected):
        raise HTTPException(status_code=401, detail="Invalid webhook token")
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail="Content-Type must be application/json")
    raw = await request.body()
    if len(raw) > 65536:
        raise HTTPException(status_code=413, detail="Webhook payload exceeds 64 KiB")
    try:
        item = WebhookMetadata.model_validate_json(raw)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Invalid metadata payload") from exc
    received_at = datetime.now(timezone.utc)
    played_at = item.played_at or received_at
    metadata = {
        "id": source["id"], "station_id": source.get("station_id") or source["id"], "name": source["name"],
        "shortcode": source.get("station_id") or source["id"],
        "input_type": "webhook", "online": True,
        "artist": item.artist.strip(), "title": item.title.strip(),
        "album": item.album.strip(), "art": item.artwork_url.strip(),
        "duration": item.duration, "is_live": item.is_live,
        "dj": item.dj, "listeners": item.listeners,
        "next_title": item.next_title.strip(),
        "received_at": received_at.isoformat(),
        "played_at": played_at.astimezone(timezone.utc).isoformat(),
    }
    changed = record_now_playing(metadata, metadata["received_at"])
    metadata["metadata_changed"] = changed
    latest_stations[:] = [value for value in latest_stations if value.get("id") != source["id"]]
    latest_stations.append(metadata)
    if changed:
        await dispatch_metadata(metadata)
    return {"accepted": True, "metadata_changed": changed, "station_id": metadata["shortcode"]}


@app.delete("/api/inputs/{input_id}", status_code=204)
async def remove_input(input_id: str) -> Response:
    if not delete_input(input_id):
        raise HTTPException(status_code=404, detail="Input not found")
    return Response(status_code=204)


@app.get("/api/merge")
async def merge_profiles() -> dict[str, Any]:
    profiles = list_merge_profiles()
    return {"count": len(profiles), "profiles": profiles, "fields": list(MERGE_FIELDS)}


@app.get("/api/merge/{station_id}")
async def get_station_merge_profile(station_id: str) -> dict[str, Any]:
    profile = get_merge_profile(station_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Merge profile not found")
    return {"profile": profile}


@app.put("/api/merge/{station_id}")
async def put_station_merge_profile(station_id: str, item: MergeProfile) -> dict[str, Any]:
    if station_id != item.station_id:
        raise HTTPException(status_code=400, detail="Station ID in URL and request body must match.")
    known_sources = {source["id"] for source in list_inputs()}
    priority_sources = {source_id for ids in item.priorities.values() for source_id in ids}
    referenced_sources = set(item.source_ids) | priority_sources
    unknown_sources = referenced_sources - known_sources
    if unknown_sources:
        raise HTTPException(status_code=422, detail="Unknown input source IDs: " + ", ".join(sorted(unknown_sources)))
    if item.source_ids:
        outside_group = priority_sources - set(item.source_ids)
        if outside_group:
            raise HTTPException(
                status_code=422,
                detail="Field-priority sources must be members of the configured source group: " + ", ".join(sorted(outside_group)),
            )
    saved = save_merge_profile(item.model_dump())
    return {"profile": saved}


@app.post("/api/merge/{station_id}/preview")
async def preview_station_merge(station_id: str) -> dict[str, Any]:
    profile = get_merge_profile(station_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Merge profile not found")
    source_ids = set(profile.get("source_ids") or [])
    if not source_ids:
        source_ids = {source_id for ids in profile["priorities"].values() for source_id in ids}
    sources = [
        source for source in latest_stations
        if not source_ids or source["id"] in source_ids
    ]
    return {"station_id": station_id, "merged": merge_metadata(
        sources, profile["priorities"], profile["fallback"]
    ), "source_count": len(sources), "preview_only": True}


def input_schedule_payload(item: InputSchedule, schedule_id: str | None = None) -> dict[str, Any]:
    if item.start_time == item.end_time:
        raise HTTPException(status_code=422, detail="Start and end times must be different.")
    if not any(source["id"] == item.input_id for source in list_inputs()):
        raise HTTPException(status_code=422, detail="Input source does not exist.")
    return {
        "id": schedule_id or str(uuid4()),
        "station_id": item.station_id,
        "input_id": item.input_id,
        "days": item.days,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "timezone": item.timezone,
        "priority": item.priority,
        "enabled": item.enabled,
    }


@app.get("/api/input-schedules")
async def input_schedules(station_id: str | None = None) -> dict[str, Any]:
    values = list_input_schedules(station_id)
    return {"count": len(values), "schedules": values, "weekdays": [
        {"value": 0, "label": "Monday"}, {"value": 1, "label": "Tuesday"},
        {"value": 2, "label": "Wednesday"}, {"value": 3, "label": "Thursday"},
        {"value": 4, "label": "Friday"}, {"value": 5, "label": "Saturday"},
        {"value": 6, "label": "Sunday"},
    ]}


@app.post("/api/input-schedules", status_code=201)
async def create_input_schedule(item: InputSchedule) -> dict[str, Any]:
    payload = input_schedule_payload(item)
    return {"schedule": save_input_schedule(payload)}


@app.put("/api/input-schedules/{schedule_id}")
async def update_input_schedule(schedule_id: str, item: InputSchedule) -> dict[str, Any]:
    if not get_input_schedule(schedule_id):
        raise HTTPException(status_code=404, detail="Input schedule not found.")
    return {"schedule": save_input_schedule(input_schedule_payload(item, schedule_id))}


@app.delete("/api/input-schedules/{schedule_id}", status_code=204)
async def remove_input_schedule(schedule_id: str) -> Response:
    if not delete_input_schedule(schedule_id):
        raise HTTPException(status_code=404, detail="Input schedule not found.")
    return Response(status_code=204)


@app.get("/api/input-schedules/resolve/{station_id}")
async def resolve_station_input_schedule(station_id: str) -> dict[str, Any]:
    configured = list_input_schedules(station_id)
    current_inputs = {item["id"]: item for item in latest_stations}
    if not latest_stations:
        await poll_once()
        current_inputs = {item["id"]: item for item in latest_stations}
    result = resolve_input_schedule(configured, current_inputs)
    return {"station_id": station_id, "resolution": result, "checked_at": datetime.now(timezone.utc).isoformat()}


@app.get("/api/rules")
async def data_rules(station_id: str | None = None) -> dict[str, Any]:
    rules = list_data_rules(station_id)
    return {"count": len(rules), "rules": rules, "fields": list(RULE_FIELDS), "actions": list(RULE_ACTIONS)}


@app.post("/api/rules")
async def create_data_rule(item: DataRule) -> dict[str, Any]:
    payload = item.model_dump()
    payload["id"] = str(uuid4())
    return {"rule": save_data_rule(payload)}


@app.put("/api/rules/{rule_id}")
async def update_data_rule(rule_id: str, item: DataRule) -> dict[str, Any]:
    if not get_data_rule(rule_id):
        raise HTTPException(status_code=404, detail="Data rule not found")
    return {"rule": save_data_rule({**item.model_dump(), "id": rule_id})}


@app.delete("/api/rules/{rule_id}")
async def remove_data_rule(rule_id: str) -> Response:
    if not delete_data_rule(rule_id):
        raise HTTPException(status_code=404, detail="Data rule not found")
    return Response(status_code=204)


@app.post("/api/rules/preview")
async def preview_data_rules(item: DataRulePreview) -> dict[str, Any]:
    rules = list_data_rules(item.station_id)
    transformed, accepted, applied = apply_data_rules(item.metadata, rules, item.station_id)
    return {"metadata": transformed, "accepted": accepted, "applied_rule_ids": applied, "preview_only": True}




@app.get("/api/artwork")
async def artwork_library() -> dict[str, Any]:
    entries = list_artwork_entries()
    return {"count": len(entries), "entries": entries}


@app.post("/api/artwork", status_code=201)
async def create_artwork_entry(item: ArtworkEntry) -> dict[str, Any]:
    payload = item.model_dump()
    payload["id"] = re.sub(r"[^a-z0-9]+", "-", item.name.lower()).strip("-") or str(uuid4())
    if get_artwork_entry(payload["id"]):
        payload["id"] = f"{payload['id']}-{uuid4().hex[:6]}"
    return {"entry": save_artwork_entry(payload)}


@app.put("/api/artwork/{entry_id}")
async def update_artwork_entry(entry_id: str, item: ArtworkEntry) -> dict[str, Any]:
    if not get_artwork_entry(entry_id):
        raise HTTPException(status_code=404, detail="Artwork entry not found.")
    return {"entry": save_artwork_entry({**item.model_dump(), "id": entry_id})}


@app.delete("/api/artwork/{entry_id}")
async def remove_artwork_entry(entry_id: str) -> dict[str, Any]:
    if not delete_artwork_entry(entry_id):
        raise HTTPException(status_code=404, detail="Artwork entry not found.")
    return {"deleted": True, "entry_id": entry_id}


@app.post("/api/artwork/preview")
async def preview_artwork_match(item: ArtworkPreview) -> dict[str, Any]:
    metadata = dict(item.metadata)
    metadata.setdefault("station_id", item.station_id)
    return preview_artwork(metadata, list_artwork_entries())

@app.get("/api/rds")
async def rds_profiles() -> dict[str, Any]:
    profiles = list_rds_profiles()
    return {"count": len(profiles), "profiles": profiles}


@app.put("/api/rds/{station_id}")
async def update_rds_profile(station_id: str, item: RDSProfile) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", station_id):
        raise HTTPException(status_code=400, detail="Station ID may contain only letters, numbers, dots, underscores, and hyphens.")
    payload = item.model_dump()
    payload["station_id"] = station_id
    saved = save_rds_profile(payload)
    return {"profile": saved}


@app.delete("/api/rds/{station_id}")
async def remove_rds_profile(station_id: str) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", station_id):
        raise HTTPException(status_code=400, detail="Invalid station ID.")
    if not delete_rds_profile(station_id):
        raise HTTPException(status_code=404, detail="RDS profile not found.")
    return {"deleted": True, "station_id": station_id}


@app.get("/api/rds/outputs")
async def rds_output_list() -> dict[str, Any]:
    items = list_rds_outputs()
    return {"count": len(items), "outputs": items}


@app.post("/api/rds/outputs", status_code=201)
async def create_rds_output(item: RDSOutput) -> dict[str, Any]:
    payload = item.model_dump()
    payload["id"] = re.sub(r"[^a-z0-9]+", "-", item.name.lower()).strip("-") or str(uuid4())
    if get_rds_output(payload["id"]):
        payload["id"] = f"{payload['id']}-{uuid4().hex[:6]}"
    return {"output": save_rds_output(payload)}


@app.put("/api/rds/outputs/{output_id}")
async def update_rds_output(output_id: str, item: RDSOutput) -> dict[str, Any]:
    if not get_rds_output(output_id):
        raise HTTPException(status_code=404, detail="RDS output not found.")
    payload = item.model_dump()
    payload["id"] = output_id
    return {"output": save_rds_output(payload)}


@app.delete("/api/rds/outputs/{output_id}")
async def remove_rds_output(output_id: str) -> dict[str, Any]:
    if not delete_rds_output(output_id):
        raise HTTPException(status_code=404, detail="RDS output not found.")
    return {"deleted": True, "output_id": output_id}


@app.post("/api/rds/outputs/{output_id}/test")
async def test_rds_output(output_id: str) -> dict[str, Any]:
    import socket
    import asyncio
    from concurrent.futures import ThreadPoolExecutor
    item = get_rds_output(output_id)
    if not item:
        raise HTTPException(status_code=404, detail="RDS output not found.")
    if item["transport"] == "tcp":
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(item["host"], item["port"]), timeout=5.0
            )
            writer.close()
            await writer.wait_closed()
            return {"success": True, "transport": "tcp", "message": "TCP connection established. No encoder command was sent."}
        except (OSError, asyncio.TimeoutError) as exc:
            return {"success": False, "transport": "tcp", "message": str(exc)[:300]}
    if item["transport"] == "udp":
        try:
            loop = asyncio.get_running_loop()
            def resolve_target():
                return socket.getaddrinfo(item["host"], item["port"], type=socket.SOCK_DGRAM)
            await asyncio.wait_for(loop.run_in_executor(None, resolve_target), timeout=5.0)
            return {"success": True, "transport": "udp", "message": "Host and port resolved. UDP has no connection handshake, so receiver availability is not verified; no datagram was sent."}
        except (OSError, asyncio.TimeoutError) as exc:
            return {"success": False, "transport": "udp", "message": str(exc)[:300]}
    try:
        import serial
        def open_serial():
            connection = serial.Serial(item["serial_port"], item["baud_rate"], timeout=1, write_timeout=1)
            connection.close()
        await asyncio.wait_for(asyncio.get_running_loop().run_in_executor(None, open_serial), timeout=5.0)
        return {"success": True, "transport": "serial", "message": "Serial port opened successfully. No encoder command or data was sent."}
    except ImportError:
        return {"success": False, "transport": "serial", "message": "USB/Serial support is unavailable because pyserial is not installed."}
    except Exception as exc:
        return {"success": False, "transport": "serial", "message": str(exc)[:300]}


@app.get("/api/rds/{station_id}/preview")
async def preview_rds_profile(station_id: str) -> dict[str, Any]:
    profile = get_rds_profile(station_id)
    if not profile:
        raise HTTPException(status_code=404, detail="RDS profile not found")
    return {"station_id": station_id, "preview": {
        "region": profile["region"], "pi": profile["pi_code"],
        "ps": profile["ps_name"], "pty": profile["pty_code"],
        "radio_text": profile["radio_text"], "rt_plus_enabled": profile["rt_plus_enabled"],
        "tp": profile["tp"], "ta": profile["ta"], "ms": profile["ms"],
        "af_frequencies": profile["af_frequencies"],
        "transmission": "Preview only — no encoder is connected."
    }}


def scheduled_message_payload(item: ScheduledMessage, message_id: str | None = None) -> dict[str, Any]:
    return {
        "id": message_id or str(uuid4()),
        "name": item.name.strip(),
        "station_id": item.station_id,
        "artist": item.artist.strip(),
        "title": item.title.strip(),
        "album": item.album.strip(),
        "artwork_url": item.artwork_url.strip(),
        "starts_at": item.starts_at.isoformat(),
        "ends_at": item.ends_at.isoformat(),
        "enabled": item.enabled,
    }


@app.get("/api/messages")
async def messages() -> dict[str, Any]:
    values = list_scheduled_messages()
    return {"count": len(values), "messages": values}


@app.post("/api/messages", status_code=201)
async def create_message(item: ScheduledMessage) -> dict[str, Any]:
    if item.ends_at <= item.starts_at:
        raise HTTPException(status_code=422, detail="End time must be later than start time.")
    return {"message": save_scheduled_message(scheduled_message_payload(item))}


@app.put("/api/messages/{message_id}")
async def update_message(message_id: str, item: ScheduledMessage) -> dict[str, Any]:
    if not get_scheduled_message(message_id):
        raise HTTPException(status_code=404, detail="Scheduled message not found")
    if item.ends_at <= item.starts_at:
        raise HTTPException(status_code=422, detail="End time must be later than start time.")
    return {"message": save_scheduled_message(scheduled_message_payload(item, message_id))}


@app.delete("/api/messages/{message_id}", status_code=204)
async def remove_message(message_id: str) -> Response:
    if not delete_scheduled_message(message_id):
        raise HTTPException(status_code=404, detail="Scheduled message not found")
    return Response(status_code=204)


def live_override_payload(item: LiveOverride, override_id: str | None = None) -> dict[str, Any]:
    return {
        "id": override_id or str(uuid4()),
        "name": item.name.strip(),
        "station_id": item.station_id,
        "artist": item.artist.strip(),
        "title": item.title.strip(),
        "album": item.album.strip(),
        "artwork_url": item.artwork_url.strip(),
        "expires_at": item.expires_at.isoformat() if item.expires_at else None,
        "enabled": item.enabled,
    }


@app.get("/api/live-overrides")
async def live_overrides() -> dict[str, Any]:
    values = list_live_overrides()
    return {"count": len(values), "overrides": values}


@app.post("/api/live-overrides", status_code=201)
async def create_live_override(item: LiveOverride) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    if item.expires_at and item.expires_at <= now:
        raise HTTPException(status_code=422, detail="Expiry time must be in the future.")
    saved = save_live_override(live_override_payload(item))
    await dispatch_current_live_override(item.station_id)
    return {"override": saved}


@app.put("/api/live-overrides/{override_id}")
async def update_live_override(override_id: str, item: LiveOverride) -> dict[str, Any]:
    if not get_live_override(override_id):
        raise HTTPException(status_code=404, detail="Live override not found")
    if item.expires_at and item.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=422, detail="Expiry time must be in the future.")
    saved = save_live_override(live_override_payload(item, override_id))
    return {"override": saved}


@app.delete("/api/live-overrides/{override_id}", status_code=204)
async def remove_live_override(override_id: str) -> Response:
    existing = get_live_override(override_id)
    if not existing or not delete_live_override(override_id):
        raise HTTPException(status_code=404, detail="Live override not found")
    await dispatch_current_live_override(existing["station_id"])
    return Response(status_code=204)


@app.get("/api/outputs")
async def outputs() -> dict[str, Any]:
    items = list_outputs()
    return {"count": len(items), "outputs": items}


@app.post("/api/outputs", status_code=201)
async def create_output(item: OutputCreate) -> dict[str, Any]:
    if item.transport in {"icecast", "shoutcast"} and not item.server_password:
        raise HTTPException(status_code=422, detail="A streaming-server password is required.")
    payload = output_payload(item)
    if any(existing["id"] == payload["id"] for existing in list_outputs()):
        payload["id"] = f"{payload['id']}-{uuid4().hex[:6]}"
    saved = save_output(payload)
    saved.pop("server_password", None)
    saved["password_configured"] = bool(payload.get("server_password"))
    return {"output": saved}


@app.put("/api/outputs/{output_id}")
async def update_output(output_id: str, item: OutputCreate) -> dict[str, Any]:
    if not get_output(output_id):
        raise HTTPException(status_code=404, detail="Output not found")
    payload = output_payload(item, output_id)
    existing = get_output(output_id) or {}
    if item.transport in {"icecast", "shoutcast"} and not payload.get("server_password"):
        payload["server_password"] = existing.get("server_password", "")
    if item.transport in {"icecast", "shoutcast"} and not payload.get("server_password"):
        raise HTTPException(status_code=422, detail="A streaming-server password is required.")
    saved = save_output(payload)
    saved.pop("server_password", None)
    saved["password_configured"] = bool(payload.get("server_password"))
    return {"output": saved}


@app.delete("/api/outputs/{output_id}", status_code=204)
async def remove_output(output_id: str) -> Response:
    if not delete_output(output_id):
        raise HTTPException(status_code=404, detail="Output not found")
    return Response(status_code=204)


@app.post("/api/outputs/{output_id}/check")
async def check_output_connection(output_id: str) -> dict[str, Any]:
    destination = get_output(output_id)
    if not destination:
        raise HTTPException(status_code=404, detail="Output not found")
    if destination.get("transport") not in {"icecast", "shoutcast"}:
        raise HTTPException(status_code=400, detail="Connection checks are available only for Icecast and SHOUTcast outputs.")
    result = await check_streaming_server(destination)
    return {"output_id": output_id, **result}


@app.post("/api/outputs/{output_id}/test")
async def test_output(output_id: str) -> dict[str, Any]:
    destination = get_output(output_id)
    if not destination:
        raise HTTPException(status_code=404, detail="Output not found")
    sample = next((item for item in latest_stations if item.get("online")), None) or {
        "name": "Radio Metadata", "artist": "Test Artist", "title": "Radio Metadata Test",
        "album": "Test", "art": "", "duration": 180,
        "received_at": datetime.now(timezone.utc).isoformat(),
    }
    result = await deliver_output(destination, sample)
    record_output_log(destination, sample, result, datetime.now(timezone.utc).isoformat())
    return {"output_id": output_id, **result}


@app.get("/api/logs")
async def output_logs(
    limit: int = Query(default=100, ge=1, le=500),
    output_id: str | None = Query(default=None, max_length=120),
) -> dict[str, Any]:
    entries = get_output_logs(limit=limit, output_id=output_id)
    return {"count": len(entries), "logs": entries}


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


@app.delete("/api/history")
async def clear_history() -> dict[str, int]:
    deleted = clear_song_history()
    return {"deleted": deleted}


@app.get("/")
async def dashboard() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
