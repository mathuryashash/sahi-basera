"""Compare the estimator with the Times of India ground check. Generates results/toi_check.json.

Usage: python scripts/toi_check.py
Nothing here is hand-written: quotes are re-verified against the saved article,
numbers come from the saved DUSIB snapshot for 1 to 14 Jan 2026.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sahibasera import estimator  # noqa: E402
from sahibasera.parser import parse_occupancy  # noqa: E402


def toi_text(article_html: str) -> str:
    """Article body from the JSON-LD articleBody field, unescaped."""
    m = re.search(r'articleBody"?:\s*"(.*?)",\s*"', article_html, re.S)
    body = m.group(1) if m else ""
    body = body.replace('\\"', '"').replace("\\n", " ")
    return re.sub(r"\s+", " ", html.unescape(body))


def run(root: Path = ROOT) -> dict:
    gc = json.loads((root / "data" / "toi_groundcheck.json").read_text(encoding="utf-8"))
    article = toi_text((root / gc["source"]["snapshot"]).read_text("utf-8", "replace"))
    occ = parse_occupancy((root / "data/snapshots/dusib_occupancy_2026-01-01_to_2026-01-14.html").read_text("utf-8", "replace"))
    by_code = {s["ns_code"]: s for s in occ["shelters"]}
    asof = gc["source"]["ground_check_date"]

    rows = []
    for item in gc["shelters"]:
        quote_ok = item["quote"] in article
        ambiguous = len(item["ns_codes"]) > 1
        listed = item["listed"]
        beds = item["beds_counted"]
        row = {"id": item["id"], "ns_codes": item["ns_codes"], "quote_found_in_article": quote_ok,
               "listed_in_article": listed, "beds_counted_by_reporter": beds, "scored": not ambiguous and quote_ok}
        if not ambiguous:
            s = by_code[item["ns_codes"][0]]
            est = estimator.estimate(s, asof)
            row.update({
                "listed_in_dusib_snapshot": est["capacity_listed"],
                "estimator_peak_seen": est["peak_seen"],
                "estimator_last_night": est["last_night"],
                "estimator_likely_room": est["likely_room"],
                "estimator_confidence": est["confidence"],
                "listed_over_beds": round(est["capacity_listed"] / beds, 2),
                "peak_over_beds": round(est["peak_seen"] / beds, 2),
                "abs_error_listed": abs(est["capacity_listed"] - beds),
                "abs_error_peak": abs(est["peak_seen"] - beds),
                "peak_closer_than_listed": abs(est["peak_seen"] - beds) < abs(est["capacity_listed"] - beds),
                "peak_within_25pct_of_beds": abs(est["peak_seen"] - beds) <= 0.25 * beds,
                "peak_below_beds": est["peak_seen"] < beds,
            })
        else:
            row["note"] = item["match"]
        rows.append(row)

    scored = [r for r in rows if r["scored"]]
    all_est = [estimator.estimate(s, asof) for s in occ["shelters"]]
    lo, hi = gc["headline_claims"][1]["ground_low"], gc["headline_claims"][1]["ground_high"]
    result = {
        "ground_check_date": asof,
        "caveat": gc["source"]["caveat"],
        "scored_count": len(scored),
        "not_scored": [r["id"] for r in rows if not r["scored"]],
        "peak_closer_than_listed": sum(r["peak_closer_than_listed"] for r in scored),
        "peak_within_25pct_of_beds": sum(r["peak_within_25pct_of_beds"] for r in scored),
        "peak_below_reporter_beds": sum(r["peak_below_beds"] for r in scored),
        "misses_peak_not_within_25pct": [r["id"] for r in scored if not r["peak_within_25pct_of_beds"]],
        "sum_listed_scored": sum(r["listed_in_dusib_snapshot"] for r in scored),
        "sum_beds_counted_scored": sum(r["beds_counted_by_reporter"] for r in scored),
        "sum_peak_scored": sum(r["estimator_peak_seen"] for r in scored),
        "citywide": {
            "capacity_listed": sum(e["capacity_listed"] for e in all_est),
            "peak_seen_total_1_to_13_jan": sum(e["peak_seen"] for e in all_est),
            "last_night_total_13_jan": sum(e["last_night"] or 0 for e in all_est if e["last_reported"] == asof),
            "activist_ground_estimate": [lo, hi],
            "peak_total_inside_activist_range": lo <= sum(e["peak_seen"] for e in all_est) <= hi,
        },
        "rows": rows,
    }
    return result


if __name__ == "__main__":
    out = run()
    p = ROOT / "results" / "toi_check.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("rows", "caveat")}, indent=1))
    for r in out["rows"]:
        print(r["id"], "beds", r["beds_counted_by_reporter"], "listed", r["listed_in_article"],
              "peak", r.get("estimator_peak_seen"), "quote_ok", r["quote_found_in_article"])
