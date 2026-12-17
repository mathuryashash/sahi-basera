"""Deterministic estimator. Plain arithmetic, no AI decides any number.

Definitions (the rules the README quotes):
  peak_seen     = highest night headcount in the window up to the as-of date.
                  Proof that the place has held that many people. NOT a bed count.
  usable        = peak_seen. Listed capacity is never used as usable.
  likely_room   = max(0, peak_seen - last_night). Always shown as
                  "likely room, last reported <date>, call first".
  stale         = last report is more than STALE_DAYS older than the as-of date,
                  or the shelter never reports.
"""
from __future__ import annotations

from datetime import date
from statistics import mean, pstdev

STALE_DAYS = 2          # report older than this many days => stale
MIN_READINGS_MEDIUM = 5  # fewer night readings than this => low confidence
MIN_READINGS_HIGH = 10   # at least this many night readings for high confidence
CV_HIGH = 0.15           # coefficient of variation of nightly counts: stable
CV_MEDIUM = 0.35         # above this the counts jump around too much


def _d(iso: str) -> date:
    return date.fromisoformat(iso)


def confidence(n_readings: int, age_days: int | None, nights: list[int]) -> str:
    """high / medium / low from freshness and how stable the counts are.

    low    : never reports, stale, or fewer than MIN_READINGS_MEDIUM readings
    high   : fresh, >= MIN_READINGS_HIGH readings, and cv <= CV_HIGH
    medium : fresh, enough readings, cv <= CV_MEDIUM
    low    : otherwise (counts too jumpy to trust)
    """
    if not nights or age_days is None or age_days > STALE_DAYS:
        return "low"
    if n_readings < MIN_READINGS_MEDIUM:
        return "low"
    m = mean(nights)
    cv = pstdev(nights) / m if m > 0 else 0.0
    if n_readings >= MIN_READINGS_HIGH and cv <= CV_HIGH:
        return "high"
    if cv <= CV_MEDIUM:
        return "medium"
    return "low"


def estimate(shelter: dict, asof: str) -> dict:
    """Compute the numeric fields for one parsed shelter as of date `asof` (ISO).

    Only readings dated <= asof are used (replay mode uses a past asof).
    Returns the estimator fields of the Shelter contract.
    """
    asof_d = _d(asof)
    hist = [r for r in shelter["readings"] if _d(r["date"]) <= asof_d]
    nights = [r["night"] for r in hist if r["night"] is not None]
    night_rows = [r for r in hist if r["night"] is not None]
    if not night_rows:
        return {
            "capacity_listed": shelter["capacity"], "peak_seen": 0, "avg_night": None,
            "last_night": None, "last_reported": None, "likely_room": 0,
            "confidence": "low", "stale": True, "history": hist,
        }
    last = night_rows[-1]
    age = (asof_d - _d(last["date"])).days
    peak = max(nights)
    return {
        "capacity_listed": shelter["capacity"],
        "peak_seen": peak,
        "avg_night": round(mean(nights), 1),
        "last_night": last["night"],
        "last_reported": last["date"],
        "likely_room": max(0, peak - last["night"]),
        "confidence": confidence(len(nights), age, nights),
        "stale": age > STALE_DAYS,
        "history": hist,
    }


def summarize(shelters: list[dict]) -> dict:
    """Totals over estimated shelters (each already has the estimate() fields)."""
    return {
        "shelters_listed": len(shelters),
        "capacity_listed": sum(s["capacity_listed"] for s in shelters),
        "peak_seen_total": sum(s["peak_seen"] for s in shelters),
        "last_night_total": sum(s["last_night"] or 0 for s in shelters),
        "stale_count": sum(1 for s in shelters if s["stale"]),
    }
