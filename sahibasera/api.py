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
    demo = query.get("demo") == "cold" or bool(body and body.get("demo") == "cold")
    try:
        if demo:  # labelled DEMO replay of a real cold night, never a live alert
            ds_fn = service.load_demo_dataset
            asof = service.DEMO_DATE
        else:
            def ds_fn():
                return service.load_dataset(storage)
        if method == "GET" and path == "/api/summary":
            return 200, service.summary(ds_fn(), asof)
        if method == "GET" and path == "/api/shelters":
            return 200, service.shelters(ds_fn(), asof)
        if method == "GET" and path == "/api/nearest":
            for k in ("lat", "lon"):
                if k not in query:
                    return 400, {"error": f"missing {k}"}
            people = int(query.get("people", "1"))
            return 200, service.nearest(ds_fn(), _float(query, "lat"), _float(query, "lon"), people, asof)
        if method == "GET" and path == "/api/alerts":
            return 200, service.demo_alerts() if demo else service.alerts(storage)
        if method == "POST" and path == "/api/ask":
            body = body or {}
            q = str(body.get("question", "")).strip()
            if not q:
                return 400, {"error": "question is required"}
            lat, lon = body.get("lat"), body.get("lon")
            return 200, agent.ask(ds_fn(), q[:500], body.get("lang", "en"),
                                  float(lat) if lat is not None else None,
                                  float(lon) if lon is not None else None, asof, demo=demo)
    except (ValueError, TypeError) as e:
        return 400, {"error": f"bad request: {e}"}
    return 404, {"error": "not found"}
