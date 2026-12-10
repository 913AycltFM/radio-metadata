"""Optional ACRCloud audio-stream recognition connector.

Captures a short MP3 sample with the system ffmpeg executable and submits it
using ACRCloud Identify Protocol v1. ACRCloud credentials are stored server-side.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import time
from datetime import datetime, timezone
from typing import Any

import httpx


async def capture_audio_sample(audio_url: str, sample_seconds: int = 10) -> bytes:
    """Capture a bounded mono MP3 sample from an HTTP(S) live audio stream."""
    if not audio_url.startswith(("http://", "https://")):
        raise ValueError("ACRCloud audio stream URL must use HTTP or HTTPS.")
    seconds = max(8, min(15, int(sample_seconds)))
    try:
        process = await asyncio.create_subprocess_exec(
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
            "-protocol_whitelist", "http,https,tcp,tls,crypto",
            "-rw_timeout", "10000000", "-i", audio_url,
            "-t", str(seconds), "-vn", "-ac", "1", "-ar", "16000",
            "-b:a", "64k", "-f", "mp3", "pipe:1",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError as exc:
        raise ValueError("FFmpeg is required for ACRCloud stream sampling. Install the ffmpeg system package.") from exc
    try:
        sample, stderr = await asyncio.wait_for(process.communicate(), timeout=seconds + 20)
    except asyncio.TimeoutError:
        process.kill()
        await process.communicate()
        raise ValueError("Timed out while capturing an audio sample from the configured stream.")
    if process.returncode != 0:
        detail = stderr.decode("utf-8", "replace").strip()[-500:]
        raise ValueError("FFmpeg could not capture the audio stream." + (f" {detail}" if detail else ""))
    if not sample:
        raise ValueError("The configured audio stream did not produce an audio sample.")
    if len(sample) > 5 * 1024 * 1024:
        raise ValueError("Captured audio sample exceeds ACRCloud's 5 MiB request limit.")
    return sample


def acrcloud_signature(access_key: str, access_secret: str, timestamp: str) -> str:
    """Create the HMAC-SHA1 signature required by ACRCloud Identify Protocol v1."""
    string_to_sign = "\n".join(("POST", "/v1/identify", access_key, "audio", "1", timestamp))
    digest = hmac.new(access_secret.encode("ascii"), string_to_sign.encode("ascii"), hashlib.sha1).digest()
    return base64.b64encode(digest).decode("ascii")


async def recognize_stream(
    client: httpx.AsyncClient,
    source: dict[str, Any],
    *,
    record_history: bool = True,
) -> dict[str, Any]:
    """Capture a live audio sample, recognize it, and normalize track metadata."""
    import json

    from app.database import record_now_playing

    config = json.loads(source.get("input_config") or "{}")
    result: dict[str, Any] = {
        "id": source["id"], "name": source["name"], "shortcode": source["id"],
        "input_type": "acrcloud", "online": False,
    }
    audio_url = str(source.get("base_url") or "")
    host = str(config.get("acrcloud_host") or "").strip()
    access_key = str(config.get("acrcloud_access_key") or "").strip()
    access_secret = str(config.get("acrcloud_access_secret") or "")
    try:
        if not host or not access_key or not access_secret:
            raise ValueError("ACRCloud host, access key, and access secret must be configured.")
        sample = await capture_audio_sample(audio_url, config.get("acrcloud_sample_seconds", 10))
        timestamp = str(int(time.time()))
        signature = acrcloud_signature(access_key, access_secret, timestamp)
        response = await client.post(
            f"https://{host}/v1/identify",
            data={
                "access_key": access_key, "sample_bytes": str(len(sample)),
                "timestamp": timestamp, "signature": signature,
                "data_type": "audio", "signature_version": "1",
            },
            files={"sample": ("radio-sample.mp3", sample, "audio/mpeg")},
        )
        response.raise_for_status()
        payload = response.json()
        status = payload.get("status") or {}
        if status.get("code") == 1001:
            result.update({
                "online": True, "recognition_status": "no_match",
                "received_at": datetime.now(timezone.utc).isoformat(),
            })
            return result
        if status.get("code") != 0:
            raise ValueError(str(status.get("msg") or "ACRCloud recognition request failed."))
        music = (payload.get("metadata") or {}).get("music") or []
        if not music:
            result.update({
                "online": True, "recognition_status": "no_match",
                "received_at": datetime.now(timezone.utc).isoformat(),
            })
            return result
        track = music[0]
        artists = track.get("artists") or []
        artist = ", ".join(
            str(value.get("name") or "").strip()
            for value in artists if value.get("name")
        )
        title = str(track.get("title") or "").strip()
        if not title:
            raise ValueError("ACRCloud returned a match without a track title.")
        result.update({
            "online": True, "recognition_status": "matched",
            "artist": artist, "title": title,
            "album": str((track.get("album") or {}).get("name") or ""),
            "received_at": datetime.now(timezone.utc).isoformat(),
        })
        if record_history:
            result["metadata_changed"] = record_now_playing(result, result["received_at"])
    except (httpx.HTTPError, OSError, ValueError, TypeError, KeyError, asyncio.TimeoutError) as exc:
        result["error"] = str(exc) or "ACRCloud recognition failed."
    return result
