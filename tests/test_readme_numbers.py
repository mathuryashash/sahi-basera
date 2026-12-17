"""Every figure quoted in the README must match the code's output on the committed data."""
import json
import re
from pathlib import Path

from sahibasera.dataset import apply_asof, build_dataset
from sahibasera.estimator import summarize

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text("utf-8")


def test_headline_numbers(occupancy_html, list_html):
    t = summarize(apply_asof(build_dataset(occupancy_html, list_html)))
    for n in (t["capacity_listed"], t["peak_seen_total"], t["last_night_total"], t["stale_count"]):
        assert f"{n:,}" in README, n
    assert t["shelters_listed"] == 382 and "382 shelters" in README


def test_toi_numbers():
    r = json.loads((ROOT / "results" / "toi_check.json").read_text("utf-8"))
    assert f"In {r['peak_closer_than_listed']} of {r['scored_count']}, the peak headcount was closer" in README
    assert f"In {r['peak_within_25pct_of_beds']} of {r['scored_count']}, the peak was within 25 percent" in README
    assert f"{r['citywide']['peak_seen_total_1_to_13_jan']:,}" in README
    assert len(r["misses_peak_not_within_25pct"]) == 4


def test_no_em_dashes():
    assert "\u2014" not in README


def test_toi_table_matches_generated():
    import sys
    sys.path.insert(0, str(ROOT))
    from scripts.readme_table import table
    block = README.split("<!-- TOI TABLE START -->")[1].split("<!-- TOI TABLE END -->")[0].strip()
    assert block == table()


def test_headline_in_readme_and_place_count():
    places = json.loads((ROOT / "data" / "delhi_places.json").read_text("utf-8"))["places"]
    assert f"{len(places)} well-known Delhi places" in README
