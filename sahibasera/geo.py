"""Geography: haversine distance and a cached OpenStreetMap Nominatim geocoder.

Data (c) OpenStreetMap contributors, ODbL. Nominatim policy: max 1 request per
second, a User-Agent that names the project, results cached on disk.
"""
from __future__ import annotations

import json
import math
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_PATH = ROOT / "data" / "geocode_cache.json"
USER_AGENT = "sahi-basera/0.1 (WeMakeDevs x AWS Winter Hacks 2026; github.com/mathuryashash/sahi-basera)"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
# Delhi NCT bounding box: left, top, right, bottom (lon/lat). Results outside are ignored.
DELHI_VIEWBOX = (76.84, 28.88, 77.35, 28.40)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


_NOISE = re.compile(
    r"\b(prop(erty)?\.?|no\.?|plot|block|blk|gali|near|opp\.?|opposite|adj\.?|behind|at|the|bvk|ph|phase|sector|sec|"
    r"community|centre|center|hall|ground|floor|first|second|third|ist|iind|1st|2nd|3rd|ff|gf|sf|f\.f\.|g\.g\.|"
    r"ladies|women|men|male|female|family|drug|addicts|de-addiction|rehabilitation|handicapped|children|building|"
    r"bldg|extn|shelter|night|mcd|ndmc|school|primary|park|tent|porta|cabin)\b\.?", re.I)


_GENERIC = {"commercial", "property", "hospital", "station", "old", "new", "main", "colony", "village", "market"}


def clean_locality(text: str) -> str:
    """Strip building words, numbers and floor labels so a place name is left: 'Shahzada Bagh', 'Motia Khan'."""
    t = re.sub(r"\(.*?\)", " ", text)
    t = _NOISE.sub(" ", t)
    t = " ".join(w for w in re.split(r"[\s,;/&]+", t) if w and not any(c.isdigit() for c in w))
    return re.sub(r"[^\w\s\-]", " ", t).strip(" -").replace("  ", " ").strip()


def candidate_queries(name: str, address: str | None) -> list[str]:
    """Queries to try, most specific first. All end with Delhi, India (query version 2)."""
    base = re.sub(r"\(.*?\)", " ", name)
    base = re.sub(r"\b(Prop(erty)?\.?\s*No\.?\s*[\w\-/]+)\b", " ", base, flags=re.I)
    base = re.sub(r"[.;]+", " ", base)
    base = re.sub(r"\s+", " ", base).strip(" ,-")
    qs = []
    if address:
        qs.append(f"{base}, {address}, Delhi, India")
    qs.append(f"{base}, Delhi, India")
    if address:
        qs.append(f"{address}, Delhi, India")
    # place names only: whole cleaned name, then each comma-separated part of name and address
    parts = [clean_locality(name)] + [clean_locality(p) for p in name.split(",")]
    if address:
        parts += [clean_locality(address)]
    words = clean_locality(name).split()
    if len(words) > 2:
        parts += [" ".join(words[:2])]          # 'Nizamuddin Flyover Tikona' -> 'Nizamuddin Flyover'
    if words and len(words[0]) >= 7:
        parts += [words[0]]                     # 'Nizamuddin'
    for p in parts:
        if len(p) >= 4 and p.lower() not in _GENERIC:
            qs.append(f"{p}, Delhi, India")
    seen, out = set(), []
    for q in qs:
        if q not in seen:
            seen.add(q)
            out.append(q)
    return out


QUERY_VERSION = 2


def usable_position(entry: dict | None, name: str, address: str | None) -> tuple[float, float] | None:
    """Decide whether a cached Nominatim hit is trustworthy enough to rank on.

    A hit from the full shelter name (with or without the address) is kept. A hit from a
    shortened place name is kept only if the OSM result's name starts with that place name.
    This drops matches like 'GB Pant' -> 'Pant Nagar'. It cannot catch every wrong match,
    so every position stays marked approximate.
    """
    if not entry or entry.get("lat") is None:
        return None
    q = entry.get("query") or ""
    full = candidate_queries(name, address)[: 3 if address else 1]
    place = q.split(",")[0].strip().lower()
    if q in full or (place and (entry.get("display_name") or "").lower().startswith(place)):
        return entry["lat"], entry["lon"]
    return None


def load_cache(path: Path = CACHE_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_cache(cache: dict, path: Path = CACHE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def _in_delhi(lat: float, lon: float) -> bool:
    l, t, r, b = DELHI_VIEWBOX
    return l <= lon <= r and b <= lat <= t


def nominatim_lookup(query: str, session) -> dict | None:
    """One Nominatim request. Caller is responsible for the 1 request/second pacing."""
    resp = session.get(NOMINATIM, params={
        "q": query, "format": "jsonv2", "limit": 1, "countrycodes": "in",
        "viewbox": ",".join(map(str, DELHI_VIEWBOX)), "bounded": 1,
    }, headers={"User-Agent": USER_AGENT}, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if not data:
        return None
    d = data[0]
    lat, lon = float(d["lat"]), float(d["lon"])
    if not _in_delhi(lat, lon):
        return None
    return {"lat": round(lat, 6), "lon": round(lon, 6), "display_name": d.get("display_name"),
            "osm_class": d.get("category") or d.get("class"), "osm_type": d.get("type")}


def geocode_all(shelters: list[dict], cache_path: Path = CACHE_PATH, session=None,
                sleep=time.sleep, save_every: int = 20) -> dict:
    """Fill the cache for every shelter not yet tried with the current query version.

    Hits and misses are both cached. Individual query results are cached too under
    '_queries' so shared place names are asked once. Everything from Nominatim is
    marked approx=True: it is a place match from the shelter name or locality, not a
    surveyed door position.
    """
    import requests
    session = session or requests.Session()
    cache = load_cache(cache_path)
    qcache = cache.setdefault("_queries", {})
    n = 0
    for s in shelters:
        code = s["ns_code"]
        old = cache.get(code)
        if old and (old.get("lat") is not None or old.get("v") == QUERY_VERSION):
            continue
        entry = {"lat": None, "lon": None, "approx": True, "query": None, "source": "nominatim", "v": QUERY_VERSION}
        for q in candidate_queries(s["name"], s.get("address")):
            if q in qcache:
                hit = qcache[q]
            else:
                sleep(1.05)  # Nominatim usage policy: at most 1 request per second
                try:
                    hit = nominatim_lookup(q, session)
                except Exception as e:  # network trouble: do not cache, try again next run
                    print("geocode error", code, e)
                    entry = None
                    break
                qcache[q] = hit
            if hit:
                entry = {**hit, "approx": True, "query": q, "source": "nominatim", "v": QUERY_VERSION}
                break
            entry["query"] = q
        if entry is not None:
            cache[code] = entry
        n += 1
        if n % save_every == 0:
            save_cache(cache, cache_path)
    save_cache(cache, cache_path)
    return cache
