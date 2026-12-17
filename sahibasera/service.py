"""Query layer used by the local server and the Lambda handlers. All numbers come from the estimator."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from . import estimator
from .build_data import newest
from .dataset import apply_asof, build_dataset
from .geo import haversine_km, load_cache
from .parser import parse_imd_nowcast
from .storage import Storage, get_storage

IST = timezone(timedelta(hours=5, minutes=30))
MAX_RESULTS = 5

# DEMO cold-wave replay. A real cold night: IMD's Delhi monthly report for January 2026 lists
# cold wave conditions on 11 to 15 Jan 2026 (https://mausam.imd.gov.in/newdelhi/archive/2026-02-03/press_release_en.pdf).
# The shelter board's report for 1 to 14 Jan 2026 is saved in data/snapshots/, so the night of 13 Jan
# can be replayed with the real headcounts of that night. It is a replay, never presented as a live alert.
DEMO_DATE = "2026-01-13"
DEMO_OCCUPANCY = "dusib_occupancy_2026-01-01_to_2026-01-14.html"
DEMO_SOURCE = "https://mausam.imd.gov.in/newdelhi/archive/2026-02-03/press_release_en.pdf"
_demo_cache: dict = {}


def load_demo_dataset() -> dict:
    """Dataset built from the January 2026 snapshot (cached in memory)."""
    if "ds" not in _demo_cache:
        snap = newest("dusib_shelter_list_*.html").parent
        _demo_cache["ds"] = build_dataset((snap / DEMO_OCCUPANCY).read_text("utf-8", "replace"),
                                          newest("dusib_shelter_list_*.html").read_text("utf-8", "replace"),
                                          load_cache())
    return _demo_cache["ds"]


def demo_alerts() -> dict:
    """The labelled DEMO alert shown when the cold-wave replay is on."""
    return {"active": True, "demo": True, "items": [{
        "district": "Delhi", "type": "COLD WAVE (DEMO REPLAY)", "issued_at": DEMO_DATE,
        "text": (f"DEMO: replay of the real night of {DEMO_DATE}. IMD recorded cold wave conditions in Delhi "
                 f"on 11 to 15 Jan 2026. This is not a live alert. Source: {DEMO_SOURCE}")}]}


def load_dataset(storage: Storage | None = None) -> dict:
    """Dataset from storage; if empty, build it from the newest local snapshots."""
    storage = storage or get_storage()
    ds = storage.get("dataset")
    if ds is None:
        ds = build_dataset(newest("dusib_occupancy_20??-??-??.html").read_text("utf-8", "replace"),
                           newest("dusib_shelter_list_*.html").read_text("utf-8", "replace"), load_cache())
        storage.put("dataset", ds)
    return ds


def summary(ds: dict, asof: str | None = None) -> dict:
    s = estimator.summarize(apply_asof(ds, asof))
    return {"updated_at": ds["meta"].get("fetched_at") or ds["meta"].get("source_date"),
            "source_updated_text": ds["meta"]["source_updated_text"], **s}


def shelters(ds: dict, asof: str | None = None) -> list[dict]:
    return apply_asof(ds, asof)


def nearest(ds: dict, lat: float, lon: float, people: int = 1, asof: str | None = None) -> dict:
    """Rank shelters with likely room near a point.

    1. Candidates have coordinates and likely_room > 0.
    2. First choice: not stale and likely_room >= people, nearest first.
    3. If fewer than MAX_RESULTS, fill with other candidates (stale or smaller room), nearest first.
    """
    people = max(1, int(people))
    cands = []
    for s in apply_asof(ds, asof):
        if s["lat"] is None or s["lon"] is None or s["likely_room"] <= 0:
            continue
        cands.append({**s, "distance_km": round(haversine_km(lat, lon, s["lat"], s["lon"]), 2)})
    cands.sort(key=lambda s: s["distance_km"])
    first = [s for s in cands if not s["stale"] and s["likely_room"] >= people]
    rest = [s for s in cands if s not in first]
    chosen = (first + rest)[:MAX_RESULTS]
    note = (f"Likely room means the highest night headcount seen minus the last reported night count. "
            f"It is not a live bed count. Call first. {len(first)} shelter(s) have likely room for {people} "
            f"and fresh data; the rest are shown because they are close, check their flags.")
    return {"query": {"lat": lat, "lon": lon, "people": people, "date": asof}, "shelters": chosen, "note": note}


def alerts(storage: Storage | None = None, now: datetime | None = None) -> dict:
    """Active IMD nowcast warnings for Delhi districts. Reads stored alerts or the newest IMD snapshot."""
    storage = storage or get_storage()
    now = now or datetime.now(IST)
    raw = storage.get("imd_items")
    if raw is None:
        try:
            raw = parse_imd_nowcast(newest("imd_nowcast_*.xml").read_text("utf-8", "replace"))
        except SystemExit:
            raw = []
    items = []
    for it in raw:
        if not it["is_delhi"]:
            continue
        try:
            onset = datetime.fromisoformat(it["onset"]) if it["onset"] else None
            expires = datetime.fromisoformat(it["expires"]) if it["expires"] else None
        except ValueError:
            continue
        if expires and expires < now:
            continue
        if onset and onset > now + timedelta(hours=6):
            continue
        items.append({"district": it["district"], "type": it["type"], "issued_at": it["issued_at"], "text": it["text"]})
    return {"active": bool(items), "items": items}


def history(ds: dict, ns_code: str, asof: str | None = None) -> dict | None:
    for s in apply_asof(ds, asof):
        if s["ns_code"] == ns_code:
            return s
    return None
