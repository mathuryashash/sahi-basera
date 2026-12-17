"""Join, estimate and geocode: parsed sources -> the dataset the API serves."""
from __future__ import annotations

import difflib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import estimator
from .geo import usable_position
from .parser import parse_occupancy, parse_shelter_list, parse_updated_date

IST = timezone(timedelta(hours=5, minutes=30))


def norm(name: str) -> str:
    """Lowercase letters only: 'KatraMaulaBuksh' and 'Katra Maula Bux, X.' compare well."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def match_list_entry(name: str, entries: list[dict], used: set[int]) -> dict | None:
    """Match an occupancy shelter name to a shelter-list entry.

    Accept only strong matches: list name (normalised) is a prefix/substring of
    the occupancy name or the fuzzy ratio is >= 0.85. A wrong address is worse
    than no address. Each list entry is used at most once.
    """
    n = norm(name)
    best, best_score = None, 0.0
    for e in entries:
        if e["serial"] in used:
            continue
        k = norm(e["name"])
        if len(k) < 4:
            continue
        score = difflib.SequenceMatcher(None, n, k).ratio()
        if n.startswith(k) or k in n:
            score = max(score, 0.9)
        if score > best_score:
            best, best_score = e, score
    if best and best_score >= 0.85:
        used.add(best["serial"])
        return best
    return None


def build_dataset(occupancy_html: str, list_html: str, geocache: dict | None = None,
                  asof: str | None = None) -> dict:
    """Return {'meta': {...}, 'shelters': [raw+join rows], 'asof': iso}.

    Rows keep full readings so any past date can be replayed via apply_asof().
    """
    occ = parse_occupancy(occupancy_html)
    entries = parse_shelter_list(list_html)
    geocache = geocache or {}
    used: set[int] = set()
    rows = []
    for s in occ["shelters"]:
        e = match_list_entry(s["name"], entries, used)
        address = None
        if e:
            address = ", ".join(x for x in (e["location"],) if x) or None
        pos = usable_position(geocache.get(s["ns_code"]), s["name"], address)
        rows.append({
            **s,
            "address": address,
            "phone": e["phone"] if e else None,
            "lat": pos[0] if pos else None, "lon": pos[1] if pos else None,
            "geo_approx": pos is not None,  # every position is a place-name match, never a surveyed door
        })
    return {
        "meta": {
            "source_updated_text": occ["source_updated_text"],
            "source_date": parse_updated_date(occ["source_updated_text"]),
            "dates": occ["dates"],
            "list_entries": len(entries),
            "list_matched": len(used),
        },
        "shelters": rows,
    }


def apply_asof(dataset: dict, asof: str | None = None) -> list[dict]:
    """Shelter contract objects as of a date (default: the source's update date)."""
    asof = asof or dataset["meta"]["source_date"]
    out = []
    for r in dataset["shelters"]:
        est = estimator.estimate(r, asof)
        out.append({
            "ns_code": r["ns_code"], "name": r["name"], "type": r["type"], "agency": r["agency"],
            "address": r.get("address"), "phone": r.get("phone"),
            "lat": r.get("lat"), "lon": r.get("lon"), "geo_approx": r.get("geo_approx", False),
            **est,
        })
    return out


def load_json(path: Path, default=None):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default
