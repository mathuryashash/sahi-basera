import json
import threading
import urllib.request

import pytest

from sahibasera import agent, service
from sahibasera.api import route
from sahibasera.storage import LocalStorage
from conftest import make_ds, make_shelter

# Three points near Kashmere Gate (28.667, 77.228), different distances
DS = make_ds([
    make_shelter("001", "Near A", 100, [30, 40, 35, 30, 30, 30, 30, 30, 30, 30], lat=28.668, lon=77.229, phone="9810000001"),
    make_shelter("002", "Far B", 100, [30, 60, 30, 30, 30, 30, 30, 30, 30, 30], lat=28.60, lon=77.20),
    make_shelter("003", "Full C", 100, [50] * 10, lat=28.667, lon=77.228),            # peak == last: no room
    make_shelter("004", "Stale D", 100, [30, 40, 35], lat=28.667, lon=77.2285),       # last report old
    make_shelter("005", "No geo E", 100, [30, 60, 30, 30, 30, 30, 30, 30, 30, 30]),  # no coordinates
], source_date="2026-12-10")


@pytest.fixture()
def storage(tmp_path):
    st = LocalStorage(tmp_path)
    st.put("dataset", DS)
    st.put("imd_items", [])
    return st


def test_nearest_order_and_filters():
    r = service.nearest(DS, 28.667, 77.228, people=3)
    names = [s["name"] for s in r["shelters"]]
    assert names[0] == "Near A"                    # nearest fresh shelter with room >= 3
    assert "Full C" not in names and "No geo E" not in names
    assert names.index("Far B") < names.index("Stale D")  # fresh first, stale after
    assert all("distance_km" in s for s in r["shelters"])
    assert "Call first" in r["note"]


def test_nearest_people_filter_demotes_small_room():
    # Near A has likely room 10 (peak 40, last 30). 20 people do not fit there.
    r = service.nearest(DS, 28.667, 77.228, people=20)
    assert [s["name"] for s in r["shelters"]][0] == "Far B"  # room 30 fits 20


def test_replay_date():
    r = service.nearest(DS, 28.667, 77.228, people=1, asof="2026-12-03")
    near = next(s for s in r["shelters"] if s["name"] == "Near A")
    assert near["last_night"] == 35 and near["likely_room"] == 5


def test_api_routes(storage):
    st, body = route("GET", "/api/summary", {}, None, storage)
    assert st == 200 and set(body) == {"updated_at", "source_updated_text", "shelters_listed", "capacity_listed",
                                       "peak_seen_total", "last_night_total", "stale_count"}
    st, body = route("GET", "/api/shelters", {}, None, storage)
    assert st == 200 and len(body) == 5
    st, body = route("GET", "/api/nearest", {"lat": "28.667", "lon": "77.228", "people": "2"}, None, storage)
    assert st == 200 and set(body) == {"query", "shelters", "note"}
    assert route("GET", "/api/nearest", {"lon": "77"}, None, storage)[0] == 400
    assert route("GET", "/api/nearest", {"lat": "x", "lon": "77"}, None, storage)[0] == 400
    assert route("GET", "/api/summary", {"date": "12/12/2026"}, None, storage)[0] == 400
    assert route("GET", "/api/alerts", {}, None, storage) == (200, {"active": False, "items": []})
    assert route("GET", "/api/nope", {}, None, storage)[0] == 404
    assert route("POST", "/api/ask", {}, {"question": ""}, storage)[0] == 400


def test_alerts_filter_delhi_and_expiry(storage):
    from datetime import datetime, timedelta, timezone
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime(2026, 12, 18, 6, 0, tzinfo=ist)
    storage.put("imd_items", [
        {"district": "NORTH DELHI", "type": "Cold Wave", "issued_at": "x", "onset": "2026-12-18T05:00:00+05:30",
         "expires": "2026-12-18T09:00:00+05:30", "text": "Cold Wave", "is_delhi": True},
        {"district": "SOUTH DELHI", "type": "Fog", "issued_at": "x", "onset": "2026-12-17T05:00:00+05:30",
         "expires": "2026-12-17T09:00:00+05:30", "text": "Fog", "is_delhi": True},
        {"district": "MEERUT", "type": "Fog", "issued_at": "x", "onset": "2026-12-18T05:00:00+05:30",
         "expires": "2026-12-18T09:00:00+05:30", "text": "Fog", "is_delhi": False},
    ])
    a = service.alerts(storage, now)
    assert a["active"] and [i["district"] for i in a["items"]] == ["NORTH DELHI"]


def test_ask_fallback_uses_only_tool_numbers(storage, monkeypatch):
    monkeypatch.delenv("USE_BEDROCK", raising=False)
    monkeypatch.delenv("POLLY_ENABLED", raising=False)
    r = agent.ask(DS, "Where can I take 4 people near here?", "en", 28.667, 77.228)
    assert r["mode"] == "fallback" and r["audio_url"] is None
    assert [c["name"] for c in r["tool_calls"]] == ["nearest_shelters", "active_alerts"]
    assert r["tool_calls"][0]["args"]["people"] == 4
    assert "Call first" in r["answer"] and "Near A" in r["answer"]
    # every number in the answer appears in tool-result data
    import re
    allowed = {str(v) for s in r["shelters"] for v in (s["distance_km"], s["likely_room"], s["phone"])} | {"4"}
    allowed |= {p for s in r["shelters"] for p in re.findall(r"\d+", s["last_reported"])}
    nums = re.findall(r"\d+(?:\.\d+)?", r["answer"])
    for n in nums:
        assert n in allowed or any(n in a for a in allowed), n


def test_ask_hindi_and_no_location(monkeypatch):
    monkeypatch.delenv("USE_BEDROCK", raising=False)
    r = agent.ask(DS, "मुझे चार लोगों के लिए जगह चाहिए", "hi", 28.667, 77.228)
    assert r["lang"] == "hi" and "संभावित जगह" in r["answer"] and r["tool_calls"][0]["args"]["people"] == 4
    r = agent.ask(DS, "hello", "en")
    assert r["shelters"] == [] and "could not place" in r["answer"]


def test_ask_locates_by_shelter_name(monkeypatch):
    monkeypatch.delenv("USE_BEDROCK", raising=False)
    r = agent.ask(DS, "shelter near Stale please", "en")
    assert r["tool_calls"]  # "Stale" matched shelter 004's name, so a point was found
    r = agent.ask(DS, "shelter near Staal", "en")  # a misspelling maps to the closest shelter-name word
    assert r["tool_calls"]
    ds2 = make_ds([make_shelter("1", "Delhi Gate", 10, [5], lat=28.6, lon=77.2),
                   make_shelter("2", "Kashmere Gate", 10, [5], lat=28.66, lon=77.22)])
    assert agent.locate_from_text(ds2, "near Kashmire Gate") == (28.66, 77.22)
    assert agent.locate_from_text(ds2, "somewhere near Gate Kalkaji") is None  # one common word is not enough


def test_bedrock_failure_falls_back(monkeypatch):
    monkeypatch.setenv("USE_BEDROCK", "1")
    monkeypatch.setattr(agent, "bedrock_answer", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no creds")))
    r = agent.ask(DS, "2 people", "en", 28.667, 77.228)
    assert r["mode"] == "fallback"


def test_parse_people():
    assert agent.parse_people("take 12 people") == 12
    assert agent.parse_people("तीन लोग") == 3
    assert agent.parse_people("४ लोग") == 4
    assert agent.parse_people("just me") == 1


def test_local_server_end_to_end(storage, monkeypatch):
    from http.server import ThreadingHTTPServer
    from sahibasera import local_server
    monkeypatch.setattr(local_server, "STORAGE", storage)
    monkeypatch.delenv("USE_BEDROCK", raising=False)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), local_server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with urllib.request.urlopen(base + "/api/summary") as r:
            assert json.load(r)["shelters_listed"] == 5
        req = urllib.request.Request(base + "/api/ask", data=json.dumps(
            {"question": "2 people", "lang": "en", "lat": 28.667, "lon": 77.228}).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            assert json.load(r)["mode"] == "fallback"
        with pytest.raises(urllib.error.HTTPError) as ei:
            urllib.request.urlopen(base + "/../etc/passwd")
        assert ei.value.code == 404
    finally:
        srv.shutdown()
