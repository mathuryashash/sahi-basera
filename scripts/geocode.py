"""Geocode every shelter into data/geocode_cache.json (resumable, 1 request/second).

Usage: python scripts/geocode.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sahibasera.dataset import build_dataset  # noqa: E402
from sahibasera.build_data import newest  # noqa: E402
from sahibasera.geo import geocode_all  # noqa: E402

ds = build_dataset(newest("dusib_occupancy_20??-??-??.html").read_text("utf-8", "replace"),
                   newest("dusib_shelter_list_*.html").read_text("utf-8", "replace"))
cache = geocode_all(ds["shelters"])
hits = sum(1 for v in cache.values() if v.get("lat") is not None)
print(f"geocoded {hits} of {len(cache)} cached")
