import pytest

from sahibasera import estimator
from sahibasera.estimator import confidence, estimate, summarize
from conftest import make_shelter


def test_peak_last_room():
    s = make_shelter(cap=500, nights=[20, 30, 25, 22])
    e = estimate(s, "2026-12-04")
    assert e["peak_seen"] == 30 and e["last_night"] == 22 and e["likely_room"] == 8
    assert e["avg_night"] == 24.2 and e["last_reported"] == "2026-12-04"
    assert e["capacity_listed"] == 500  # listed capacity is reported but never used as usable


def test_likely_room_never_negative():
    s = make_shelter(nights=[10, 10, 10])
    assert estimate(s, "2026-12-03")["likely_room"] == 0


def test_stale_rule():
    s = make_shelter(nights=[10, 12, 11])  # last report 2026-12-03
    assert estimate(s, "2026-12-05")["stale"] is False  # 2 days old: not stale
    assert estimate(s, "2026-12-06")["stale"] is True   # 3 days old: stale


def test_never_reports_is_stale_and_low():
    e = estimate(make_shelter(nights=[None, None]), "2026-12-10")
    assert e["stale"] and e["confidence"] == "low" and e["peak_seen"] == 0
    assert e["likely_room"] == 0 and e["last_reported"] is None


def test_replay_ignores_future_readings():
    s = make_shelter(nights=[10, 50, 20, 99])
    e = estimate(s, "2026-12-03")
    assert e["peak_seen"] == 50 and e["last_night"] == 20 and len(e["history"]) == 3


def test_confidence_rules():
    steady = [50] * 12
    assert confidence(12, 1, steady) == "high"
    assert confidence(12, 3, steady) == "low"            # stale
    assert confidence(4, 0, [50] * 4) == "low"           # too few readings
    assert confidence(7, 0, [50] * 7) == "medium"        # fresh, stable, but under 10 readings
    jumpy = [10, 50, 12, 48, 11, 52, 10, 47, 12, 50]
    assert confidence(10, 0, jumpy) == "low"             # cv above CV_MEDIUM
    wobble = [30, 50, 35, 55, 30, 50, 35, 55, 30, 50]
    assert confidence(10, 0, wobble) == "medium"         # cv between the two limits
    assert confidence(0, None, []) == "low"


def test_summarize_totals():
    rows = [estimate(make_shelter("001", cap=100, nights=[10, 20]), "2026-12-02"),
            estimate(make_shelter("002", cap=50, nights=[None, None]), "2026-12-02")]
    t = summarize(rows)
    assert t == {"shelters_listed": 2, "capacity_listed": 150, "peak_seen_total": 20,
                 "last_night_total": 20, "stale_count": 1}


def test_real_data_gap(occupancy_html, list_html):
    """Headline: listed capacity far above what the board's own counts ever showed."""
    from sahibasera.dataset import apply_asof, build_dataset
    t = summarize(apply_asof(build_dataset(occupancy_html, list_html)))
    assert t["shelters_listed"] == 382 and t["capacity_listed"] == 20940
    assert t["peak_seen_total"] < t["capacity_listed"] / 2
