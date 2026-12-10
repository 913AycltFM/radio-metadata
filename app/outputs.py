from __future__ import annotations

import json
import re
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
    method = destination["method"].upper()
    url = render_template(destination["url"], metadata, url=True)
    headers = {"Accept": "application/json, text/plain, */*"}
    content_type = destination.get("content_type") or "application/json"
    body = render_template(destination.get("payload_template") or DEFAULT_TEMPLATE, metadata, json_mode=content_type == "application/json", form_mode=content_type == "application/x-www-form-urlencoded")
    timeout = httpx.Timeout(10.0, connect=5.0)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            if method == "GET":
                response = await client.get(url, headers=headers)
            elif method == "POST":
                headers["Content-Type"] = content_type
                if content_type == "application/json":
                    json.loads(body)
                response = await client.post(url, content=body.encode("utf-8"), headers=headers)
            else:
                return {"success": False, "status_code": None, "message": "Unsupported HTTP method"}
        return {
            "success": response.is_success,
            "status_code": response.status_code,
            "message": "Request delivered" if response.is_success else f"Destination returned HTTP {response.status_code}",
        }
    except (httpx.HTTPError, ValueError) as exc:
        return {"success": False, "status_code": None, "message": str(exc)[:500]}
