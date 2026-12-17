"""Ask box, deterministic fallback: five Hindi and five English questions, plus the place dictionary."""
import json

import pytest

from sahibasera import agent, service
from sahibasera.api import route
from sahibasera.geo import haversine_km
from sahibasera.storage import LocalStorage
from conftest import make_ds, make_shelter

# Shelters placed next to three dictionary places so the nearest one proves the place was understood.
DS = make_ds([
    make_shelter("001", "Near Kashmere", 100, [30, 40, 30, 30, 30, 30], lat=28.6670, lon=77.2290),
    make_shelter("002", "Near Lajpat", 100, [30, 40, 30, 30, 30, 30], lat=28.5665, lon=77.2435),
    make_shelter("003", "Near Rohini", 100, [30, 40, 30, 30, 30, 30], lat=28.7065, lon=77.1090),
    make_shelter("004", "Near Saket", 100, [30, 40, 30, 30, 30, 30], lat=28.5240, lon=77.2100),
    make_shelter("005", "Near Anand Vihar", 100, [30, 40, 30, 30, 30, 30], lat=28.6470, lon=77.3150),
], source_date="2026-12-06")

HINDI = [
    ("कश्मीरी गेट के पास 2 लोग कहाँ जा सकते हैं?", "Near Kashmere"),
    ("लाजपत नगर के पास चार लोगों के लिए जगह कहाँ है?", "Near Lajpat"),
    ("रोहिणी में आज रात शेल्टर चाहिए", "Near Rohini"),
    ("साकेत के पास कोई शेल्टर है", "Near Saket"),
    ("आनंद विहार स्टेशन के पास ३ लोग", "Near Anand Vihar"),
]
ENGLISH = [
    ("Where can 2 people go near Kashmere Gate tonight?", "Near Kashmere"),
    ("shelter near Lajpat Nagar for four people", "Near Lajpat"),
    ("any room in Rohini?", "Near Rohini"),
    ("I am at Saket, need a place for 1 person", "Near Saket"),
    ("which shelters near anand vihar have room", "Near Anand Vihar"),
]


@pytest.mark.parametrize("question,expected", HINDI)
def test_hindi_place_names(question, expected):
    r = agent.fallback_answer(DS, question, "hi")
    assert r["mode"] == "fallback" and r["shelters"], r["answer"]
    assert r["shelters"][0]["name"] == expected
    assert "फ़ोन" in r["answer"]  # the call-first line is in Hindi


@pytest.mark.parametrize("question,expected", ENGLISH)
def test_english_place_names(question, expected):
    r = agent.fallback_answer(DS, question, "en")
    assert r["shelters"][0]["name"] == expected
    assert "Call first" in r["answer"]


def test_hindi_people_count_and_nukta_variants():
    assert agent.parse_people("३ लोग") == 3
    a = agent.locate_place("हौज़ खास में")   # with nukta
    b = agent.locate_place("हौज खास में")    # without nukta
    assert a is not None and a == b


def test_place_in_question_beats_browser_position():
    # browser sends central Delhi; the typed place is Rohini
    r = agent.fallback_answer(DS, "रोहिणी के पास", "hi", lat=28.6139, lon=77.209)
    assert r["shelters"][0]["name"] == "Near Rohini"


def test_unknown_place_asks_for_location():
    r = agent.fallback_answer(DS, "कहीं जगह है?", "hi")
    assert r["shelters"] == [] and "लोकेशन" in r["answer"]


def test_ascii_name_needs_word_edges():
    assert agent.locate_place("kitoo") is None  # "ito" inside another word


def test_place_dictionary_is_sane():
    places = agent.load_places()
    assert len(places) >= 40
    doc = json.loads(agent.PLACES_PATH.read_text(encoding="utf-8"))
    assert "OpenStreetMap" in doc["source"]
    for p in places:
        assert haversine_km(28.6139, 77.209, p["lat"], p["lon"]) < 40  # inside Delhi
        assert p["hi"], p["en"]


def test_ask_endpoint_hindi(tmp_path):
    st = LocalStorage(tmp_path)
    st.put("dataset", DS)
    st.put("imd_items", [])
    status, body = route("POST", "/api/ask", {}, {"question": "कश्मीरी गेट के पास 2 लोग", "lang": "hi"}, st)
    assert status == 200 and body["shelters"][0]["name"] == "Near Kashmere"


def test_demo_cold_wave_replay_is_labelled_and_dated():
    status, alerts = route("GET", "/api/alerts", {"demo": "cold"}, None)
    assert status == 200 and alerts["active"] and alerts["demo"] is True
    assert "DEMO" in alerts["items"][0]["type"] and service.DEMO_DATE in alerts["items"][0]["text"]
    status, near = route("GET", "/api/nearest", {"lat": "28.667", "lon": "77.228", "demo": "cold"}, None)
    assert status == 200 and near["query"]["date"] == service.DEMO_DATE and len(near["shelters"]) >= 3
    status, summ = route("GET", "/api/summary", {"demo": "cold"}, None)
    assert summ["capacity_listed"] == 20940  # same list as results/toi_check.json


def test_static_server_stays_inside_web():
    from sahibasera import local_server
    assert local_server.resolve_static("/") is not None
    assert local_server.resolve_static("/../README.md") is None
    assert local_server.resolve_static("/%2e%2e/README.md") is None
    assert local_server.resolve_static("/app.py") is None


def test_build_data_accepts_snapshot_names_only():
    from sahibasera import build_data
    with pytest.raises(SystemExit):
        build_data.snapshot_arg("../../README.md")
