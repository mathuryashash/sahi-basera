"""Build data/store/dataset.json from the saved snapshots (offline, no network).

Usage: python -m sahibasera.build_data [occupancy.html] [shelter_list.html]
Defaults to the newest snapshots in data/snapshots/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .dataset import build_dataset
from .geo import load_cache
from .storage import LocalStorage, ROOT


def newest(pattern: str) -> Path:
    files = sorted((ROOT / "data" / "snapshots").glob(pattern))
    if not files:
        raise SystemExit(f"no snapshot matching {pattern}")
    return files[-1]


def main(argv: list[str]) -> None:
    occ = Path(argv[1]) if len(argv) > 1 else newest("dusib_occupancy_20??-??-??.html")
    lst = Path(argv[2]) if len(argv) > 2 else newest("dusib_shelter_list_*.html")
    ds = build_dataset(occ.read_text("utf-8", "replace"), lst.read_text("utf-8", "replace"), load_cache())
    ds["meta"]["occupancy_snapshot"] = occ.name
    ds["meta"]["list_snapshot"] = lst.name
    LocalStorage().put("dataset", ds)
    print(json.dumps(ds["meta"], indent=1)[:600])
    print("shelters:", len(ds["shelters"]))


if __name__ == "__main__":
    main(sys.argv)
