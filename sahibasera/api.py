"""Framework-free API router: used by the local server and by the Lambda handler."""
from __future__ import annotations

import re
from datetime import date

from . import agent, service
from .storage import Storage, get_storage

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _float(q: dict, k: str) -> float:
    return float(q[k])


def route(method: str, path: str, query: dict, body: dict | None, storage: Storage | None = None) -> tuple[int, object]:
    """Return (http_status, json_body). `query` maps names to single string values."""
    storage = storage or get_storage()
    path = path.rstrip("/") or "/"
    asof = query.get("date")
    if asof is not None:
        try:
            if not _DATE.match(asof):
                raise ValueError
            date.fromisoformat(asof)
        except ValueError:
            return 400, {"error": "date must be YYYY-MM-DD"}
    try:
        if method == "GET" and path == "/api/summary":
            return 200, service.summary(service.load_dataset(storage), asof)
        if method == "GET" and path == "/api/shelters":
            return 200, service.shelters(service.load_dataset(storage), asof)
        if method == "GET" and path == "/api/nearest":
            for k in ("lat", "lon"):
                if k not in query:
                    return 400, {"error": f"missing {k}"}
            people = int(query.get("people", "1"))
            return 200, service.nearest(service.load_dataset(storage), _float(query, "lat"), _float(query, "lon"), people, asof)
        if method == "GET" and path == "/api/alerts":
            return 200, service.alerts(storage)
        if method == "POST" and path == "/api/ask":
            body = body or {}
            q = str(body.get("question", "")).strip()
            if not q:
                return 400, {"error": "question is required"}
            lat, lon = body.get("lat"), body.get("lon")
            return 200, agent.ask(service.load_dataset(storage), q[:500], body.get("lang", "en"),
                                  float(lat) if lat is not None else None,
                                  float(lon) if lon is not None else None, asof)
    except (ValueError, TypeError) as e:
        return 400, {"error": f"bad request: {e}"}
    return 404, {"error": "not found"}
