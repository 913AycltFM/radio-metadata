from __future__ import annotations

import asyncio
import json
import re
import socket
from typing import Any
from urllib.parse import quote, quote_plus

import httpx

PLACEHOLDER = re.compile(r"\{(artist|title|album|artwork_url|station|duration|played_at)\}")
DEFAULT_TEMPLATE = '{"artist":"{artist}","title":"{title}","album":"{album}","artwork_url":"{artwork_url}","station":"{station}","duration":{duration},"played_at":"{played_at}"}'


def render_template(template: str, metadata: dict[str, Any], *, url: bool = False, json_mode: bool = False, form_mode: bool = False) -> str:
    values = {
        "artist": str(metadata.get("artist") or ""),
        "title": str(metadata.get("title") or ""),
        "album": str(metadata.get("album") or ""),
        "artwork_url": str(metadata.get("artwork_url") or metadata.get("art") or ""),
        "station": str(metadata.get("station") or metadata.get("name") or ""),
        "duration": metadata.get("duration") if metadata.get("duration") is not None else "null",
        "played_at": str(metadata.get("played_at") or metadata.get("received_at") or ""),
    }
    def replace(match: re.Match[str]) -> str:
        value = str(values[match.group(1)])
        if url:
            return quote(value, safe="")
        if form_mode:
            return quote_plus(value, safe="")
        if json_mode and match.group(1) != "duration":
            return json.dumps(value)[1:-1]
        return value
    return PLACEHOLDER.sub(replace, template)


async def deliver_output(destination: dict[str, Any], metadata: dict[str, Any]) -> dict[str, Any]:
    transport = str(destination.get("transport") or "http").lower()
    body_template = destination.get("payload_template") or DEFAULT_TEMPLATE
    content_type = destination.get("content_type") or "application/json"
    body = render_template(
        body_template, metadata,
        json_mode=content_type == "application/json",
        form_mode=content_type == "application/x-www-form-urlencoded",
    )
    payload = body.encode("utf-8")
    if transport in {"tcp", "udp"}:
        host = str(destination.get("host") or "").strip()
        port = int(destination.get("port") or 0)
        if not host or not 1 <= port <= 65535:
            return {"success": False, "status_code": None, "message": "TCP/UDP host or port is not configured."}
        if transport == "tcp":
            writer = None
            try:
                reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=5.0)
                writer.write(payload + (b"\\n" if destination.get("append_newline", True) else b""))
                await asyncio.wait_for(writer.drain(), timeout=5.0)
                return {"success": True, "status_code": None, "message": f"Sent {len(payload)} bytes over TCP to {host}:{port}."}
            except (OSError, asyncio.TimeoutError) as exc:
                return {"success": False, "status_code": None, "message": str(exc)[:500] or "TCP delivery failed."}
            finally:
                if writer is not None:
                    writer.close()
                    try:
                        await writer.wait_closed()
                    except OSError:
                        pass
        try:
            loop = asyncio.get_running_loop()
            addresses = await asyncio.wait_for(
                loop.getaddrinfo(host, port, type=socket.SOCK_DGRAM), timeout=5.0
            )
            if not addresses:
                raise OSError("Destination host did not resolve.")
            family, socktype, proto, _, address = addresses[0]
            sock = socket.socket(family, socktype, proto)
            try:
                sock.setblocking(False)
                await asyncio.wait_for(
                    loop.run_in_executor(None, sock.sendto, payload, address), timeout=5.0
                )
            finally:
                sock.close()
            return {"success": True, "status_code": None, "message": f"Sent {len(payload)} bytes over UDP to {host}:{port}."}
        except (OSError, asyncio.TimeoutError) as exc:
            return {"success": False, "status_code": None, "message": str(exc)[:500] or "UDP delivery failed."}

    if transport in {"icecast", "shoutcast"}:
        base_url = str(destination.get("url") or "").rstrip("/")
        username = str(destination.get("server_username") or "admin")
        password = str(destination.get("server_password") or "")
        artist = str(metadata.get("artist") or "").strip()
        title = str(metadata.get("title") or "").strip()
        song = f"{artist} - {title}" if artist and title else artist or title
        if not base_url or not password or not song:
            return {"success": False, "status_code": None, "message": "Streaming-server URL, password, and track title are required."}
        if transport == "icecast":
            mount = str(destination.get("mount") or "").strip()
            if not mount.startswith("/") or any(ord(c) < 32 for c in mount):
                return {"success": False, "status_code": None, "message": "Icecast mountpoint must start with /."}
            endpoint = base_url + "/admin/metadata"
            params = {"mount": mount, "mode": "updinfo", "song": song, "charset": "UTF-8"}
            auth = (username or "admin", password)
        else:
            try:
                stream_id = int(destination.get("stream_id") or 1)
                if stream_id < 1:
                    raise ValueError
            except (TypeError, ValueError):
                return {"success": False, "status_code": None, "message": "SHOUTcast stream ID must be a positive integer."}
            endpoint = base_url + "/admin.cgi"
            params = {"sid": str(stream_id), "mode": "updinfo", "song": song, "pass": password}
            auth = None
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0), follow_redirects=False) as client:
                response = await client.get(endpoint, params=params, auth=auth)
            success = response.is_success and "error" not in response.text.lower()
            message = "Streaming-server metadata update accepted" if success else (f"Streaming server returned HTTP {response.status_code}" if not response.is_success else "Streaming server rejected the metadata update.")
            return {"success": success, "status_code": response.status_code, "message": message}
        except httpx.HTTPError as exc:
            if transport == "shoutcast":
                return {"success": False, "status_code": None, "message": "SHOUTcast metadata request failed; check server reachability and DNAS credentials."}
            return {"success": False, "status_code": None, "message": str(exc)[:500]}

    method = destination["method"].upper()
    url = render_template(destination["url"], metadata, url=True)
    headers = {"Accept": "application/json, text/plain, */*"}
    timeout = httpx.Timeout(10.0, connect=5.0)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            if method == "GET":
                response = await client.get(url, headers=headers)
            elif method == "POST":
                headers["Content-Type"] = content_type
                if content_type == "application/json":
                    json.loads(body)
                response = await client.post(url, content=payload, headers=headers)
            else:
                return {"success": False, "status_code": None, "message": "Unsupported HTTP method"}
        return {
            "success": response.is_success,
            "status_code": response.status_code,
            "message": "Request delivered" if response.is_success else f"Destination returned HTTP {response.status_code}",
        }
    except (httpx.HTTPError, ValueError) as exc:
        return {"success": False, "status_code": None, "message": str(exc)[:500]}
