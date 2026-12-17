import json

from sahibasera.geo import candidate_queries, geocode_all, haversine_km, load_cache
from sahibasera.storage import LocalStorage
from scripts import toi_check


def test_haversine():
    assert haversine_km(28.6, 77.2, 28.6, 77.2) == 0
    d = haversine_km(28.6139, 77.2090, 28.6562, 77.2410)  # Connaught Place to Red Fort area
    assert 5 < d < 7


def test_candidate_queries():
    q = candidate_queries("Delhi Gate (GF)-Handicapped", "Main Bazar Delhi Gate")
    assert q[0].startswith("Delhi Gate -Handicapped, Main Bazar") or "Main Bazar" in q[0]
    assert all(x.endswith("Delhi, India") for x in q)
    assert len(set(q)) == len(q)


class FakeResp:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


class FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, params, headers, timeout):
        self.calls.append(params["q"])
        assert "sahi-basera" in headers["User-Agent"]
        if "Hit" in params["q"]:
            return FakeResp([{"lat": "28.65", "lon": "77.23", "display_name": "x", "category": "amenity", "type": "x"}])
        if "Outside" in params["q"]:
            return FakeResp([{"lat": "19.0", "lon": "72.8"}])
        return FakeResp([])


def test_geocode_cache_and_pacing(tmp_path):
    sleeps, sess = [], FakeSession()
    shelters = [{"ns_code": "1", "name": "Hit Place", "address": None},
                {"ns_code": "2", "name": "Miss Place", "address": "Some road"},
                {"ns_code": "3", "name": "Outside Place", "address": None}]
    path = tmp_path / "g.json"
    cache = geocode_all(shelters, path, sess, sleep=sleeps.append)
    assert cache["1"]["lat"] == 28.65 and cache["1"]["approx"] is True
    assert cache["2"]["lat"] is None and cache["3"]["lat"] is None  # misses are cached too
    assert all(s >= 1.0 for s in sleeps) and len(sleeps) == len(sess.calls)  # 1 request per second
    n = len(sess.calls)
    geocode_all(shelters, path, sess, sleep=sleeps.append)
    assert len(sess.calls) == n  # second run is fully cached
    assert load_cache(path) == cache


def test_committed_geocode_cache_is_approx_and_in_delhi():
    c = load_cache()
    for k, v in c.items():
        if k == "_queries":
            continue
        if v["lat"] is not None:
            assert v["approx"] is True and 28.40 <= v["lat"] <= 28.88 and 76.84 <= v["lon"] <= 77.35


def test_local_storage_roundtrip(tmp_path):
    st = LocalStorage(tmp_path)
    assert st.get("x") is None
    st.put("x", {"a": "हिन्दी", "b": [1, 2]})
    assert st.get("x") == {"a": "हिन्दी", "b": [1, 2]}


def test_toi_quotes_exist_and_check_runs():
    out = toi_check.run()
    assert all(r["quote_found_in_article"] for r in out["rows"])  # every quote is verbatim in the saved article
    assert out["scored_count"] == 8 and out["not_scored"] == ["yamuna_bazar"]
    saved = json.loads((toi_check.ROOT / "results" / "toi_check.json").read_text("utf-8"))
    assert saved["peak_within_25pct_of_beds"] == out["peak_within_25pct_of_beds"]  # committed result is current


def test_usable_position_rule():
    from sahibasera.geo import usable_position
    full = {"lat": 28.6, "lon": 77.2, "query": "Hit Place, Delhi, India", "display_name": "Other"}
    assert usable_position(full, "Hit Place", None) == (28.6, 77.2)           # full-name hit is kept
    short = {"lat": 28.6, "lon": 77.2, "query": "GB Pant, Delhi, India", "display_name": "Pant Nagar, Delhi"}
    assert usable_position(short, "GB Pant Hospital-4 near Gate", None) is None  # short-name hit must start with it
    ok = {"lat": 28.6, "lon": 77.2, "query": "Kalkaji, Delhi, India", "display_name": "Kalkaji, South Delhi"}
    assert usable_position(ok, "Community Hall Kalkaji", None) == (28.6, 77.2)
    assert usable_position({"lat": None, "lon": None}, "x", None) is None
    assert usable_position(None, "x", None) is None


def test_readme_geo_count_matches_data():
    from sahibasera.build_data import newest
    from sahibasera.dataset import apply_asof, build_dataset
    ds = build_dataset(newest("dusib_occupancy_20??-??-??.html").read_text("utf-8", "replace"),
                       newest("dusib_shelter_list_*.html").read_text("utf-8", "replace"), load_cache())
    sh = apply_asof(ds)
    readme = (toi_check.ROOT / "README.md").read_text("utf-8")
    placed = sum(1 for s in sh if s["lat"] is not None)
    rep_placed = sum(1 for s in sh if s["lat"] is not None and s["peak_seen"] > 0)
    rep = sum(1 for s in sh if s["peak_seen"] > 0)
    assert f"{placed} of 382 shelters could be placed ({rep_placed} of the {rep} that ever report)" in readme
