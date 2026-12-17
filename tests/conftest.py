import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SNAP = ROOT / "data" / "snapshots"


def read(name: str) -> str:
    return (SNAP / name).read_text("utf-8", "replace")


@pytest.fixture(scope="session")
def occupancy_html():
    return read("dusib_occupancy_2026-12-18.html")


@pytest.fixture(scope="session")
def list_html():
    return read("dusib_shelter_list_2026-12-18.html")


@pytest.fixture(scope="session")
def imd_xml():
    return read("imd_nowcast_2026-12-18.xml")


def make_shelter(code="001", name="Test", cap=100, nights=(), start="2026-12-01", lat=None, lon=None, phone=None):
    """Synthetic shelter row in dataset format. nights: list of ints or None per consecutive date."""
    from datetime import date, timedelta
    d0 = date.fromisoformat(start)
    readings = []
    for i, n in enumerate(nights):
        if n is None:
            continue
        readings.append({"date": (d0 + timedelta(days=i)).isoformat(), "day": n, "night": n})
    return {"serial": int(code), "ns_code": code, "name": name, "type": "Rcc Building", "capacity": cap,
            "agency": "X", "readings": readings, "address": None, "phone": phone, "lat": lat, "lon": lon,
            "geo_approx": lat is not None}


def make_ds(rows, source_date="2026-12-10"):
    return {"meta": {"source_updated_text": "Test", "source_date": source_date, "dates": []}, "shelters": rows}
