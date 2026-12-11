from __future__ import annotations

import asyncio
import json
import re
import socket
import xml.etree.ElementTree as ET
from typing import Any
from pathlib import Path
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


async def check_streaming_server(destination: dict[str, Any]) -> dict[str, Any]:
    """Check the public HTTP listener without authenticating or changing metadata."""
    transport = str(destination.get("transport") or "").lower()
    if transport not in {"icecast", "shoutcast"}:
        return {"success": False, "reachable": False, "status_code": None,
                "message": "Connection checks are available only for Icecast and SHOUTcast outputs."}
    base_url = str(destination.get("url") or "").rstrip("/")
    if not base_url:
        return {"success": False, "reachable": False, "status_code": None,
                "message": "Streaming-server URL is not configured."}
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(8.0, connect=4.0), follow_redirects=False
        ) as client:
            response = await client.get(base_url, headers={"Accept": "text/html,application/xml"})
        status = response.status_code
        if status < 500:
            if status in {401, 403}:
                message = (
                    f"Server is reachable (HTTP {status}) and requires authorization. "
                    "This safe check does not verify credentials or send metadata."
                )
            else:
                message = (
                    f"Server responded with HTTP {status}. Network reachability is confirmed; "
                    "admin credentials, mount permissions, and metadata updates are not tested."
                )
            return {"success": True, "reachable": True, "status_code": status, "message": message}
        return {
            "success": False, "reachable": True, "status_code": status,
            "message": f"Server is reachable but returned HTTP {status}; check the streaming service or reverse proxy.",
        }
    except httpx.HTTPError:
        return {
            "success": False, "reachable": False, "status_code": None,
            "message": "Could not reach the streaming server. Check the URL, DNS, firewall, port, and TLS certificate.",
        }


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
    if transport == "file":
        file_path = str(destination.get("file_path") or "").strip()
        path = Path(file_path)
        if not path.is_absolute():
            return {"success": False, "status_code": None, "message": "File output requires an absolute metadata file path."}
        if not str(metadata.get("title") or "").strip():
            return {"success": False, "status_code": None, "message": "A track title is required for Live365 metadata."}
        try:
            await asyncio.to_thread(path.write_text, body, encoding="utf-8")
            return {"success": True, "status_code": None, "message": f"Wrote {len(payload)} bytes of metadata to {path}."}
        except OSError as exc:
            return {"success": False, "status_code": None, "message": str(exc)[:500] or "Metadata file write failed."}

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
        retryable_statuses = {429, 500, 502, 503, 504}
        response = None
        last_error = None
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0), follow_redirects=False) as client:
                    response = await client.get(endpoint, params=params, auth=auth)
                if response.status_code not in retryable_statuses or attempt == 2:
                    break
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt == 2:
                    break
            await asyncio.sleep(0.25 * (2 ** attempt))
        if response is None:
            if transport == "shoutcast":
                message = "SHOUTcast metadata request failed after 3 attempts; check server reachability and DNAS credentials."
            else:
                message = "Icecast metadata request failed after 3 attempts; check server reachability and mount credentials."
            return {"success": False, "status_code": None, "message": message}
        if not response.is_success:
            return {"success": False, "status_code": response.status_code, "message": f"Streaming server returned HTTP {response.status_code} after retry policy."}
        response_text = response.text.strip()
        if transport == "icecast":
            try:
                root = ET.fromstring(response_text)
                returned = (root.findtext("return") or "").strip()
                server_message = (root.findtext("message") or "").strip()
                success = returned == "1" and "metadata update successful" in server_message.lower()
            except ET.ParseError:
                success = "metadata update successful" in response_text.lower()
            message = "Icecast confirmed the metadata update." if success else "Icecast returned HTTP success but did not confirm the metadata update; verify mountpoint, authentication, and source codec."
        else:
            lowered = response_text.lower()
            rejected = any(term in lowered for term in ("invalid password", "access denied", "not authorized", "not valid", "failed", "error"))
            success = not rejected
            message = "SHOUTcast accepted the metadata update request." if success else "SHOUTcast rejected the metadata update; check the DNAS admin password and stream ID."
        return {"success": success, "status_code": response.status_code, "message": message}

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
