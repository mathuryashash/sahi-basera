"""Build data/delhi_places.json: about 45 well-known Delhi places with Hindi spellings and coordinates.

Usage: python scripts/build_places.py   (needs network, 1 request per second to Nominatim)
Coordinates come from OpenStreetMap Nominatim (c) OpenStreetMap contributors, ODbL.
Hindi spellings in scripts/place_list.json are written by hand, the numbers are not.
A place whose lookup falls outside Delhi is dropped and reported.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sahibasera.geo import NOMINATIM, USER_AGENT, _in_delhi  # noqa: E402


def main() -> None:
    places = json.loads((ROOT / "scripts" / "place_list.json").read_text(encoding="utf-8"))
    out, dropped = [], []
    with requests.Session() as s:
        for p in places:
            r = s.get(NOMINATIM, params={"q": p["query"], "format": "jsonv2", "limit": 1, "countrycodes": "in"},
                      headers={"User-Agent": USER_AGENT}, timeout=30)
            r.raise_for_status()
            hits = r.json()
            time.sleep(1.1)
            if not hits or not _in_delhi(float(hits[0]["lat"]), float(hits[0]["lon"])):
                dropped.append(p["en"])
                continue
            out.append({"en": p["en"], "hi": p["hi"], "lat": round(float(hits[0]["lat"]), 5),
                        "lon": round(float(hits[0]["lon"]), 5), "osm": f"{hits[0].get('osm_type')}/{hits[0].get('osm_id')}"})
    doc = {"source": "OpenStreetMap Nominatim, (c) OpenStreetMap contributors, ODbL. https://www.openstreetmap.org/copyright",
           "places": out}
    (ROOT / "data" / "delhi_places.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("kept", len(out), "dropped", dropped)


if __name__ == "__main__":
    main()
