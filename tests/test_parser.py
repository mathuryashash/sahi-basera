from sahibasera.dataset import apply_asof, build_dataset
from sahibasera.parser import parse_imd_nowcast, parse_occupancy, parse_shelter_list, parse_updated_date


def test_occupancy_shape(occupancy_html):
    o = parse_occupancy(occupancy_html)
    assert len(o["dates"]) == 17
    assert o["dates"][0] == "2026-12-01" and o["dates"][-1] == "2026-12-17"
    assert len(o["shelters"]) == 382
    assert sum(s["capacity"] for s in o["shelters"]) == 20940
    assert o["summary"]["listed_capacity"] == 20940
    assert o["source_updated_text"].startswith("Fri, 18 Dec, 2026")


def test_occupancy_first_row_values(occupancy_html):
    s = parse_occupancy(occupancy_html)["shelters"][0]
    assert s["ns_code"] == "001" and s["capacity"] == 150 and s["agency"] == "SPYM"
    assert s["type"] == "Rcc Building"
    assert s["readings"][0] == {"date": "2026-12-01", "day": 35, "night": 64}
    # 17 Dec is NA for everyone at the time of the snapshot: dropped, not zero
    assert s["readings"][-1]["date"] == "2026-12-16"


def test_na_rows_have_no_readings(occupancy_html):
    rows = {s["ns_code"]: s for s in parse_occupancy(occupancy_html)["shelters"]}
    assert rows["838"]["readings"] == []  # Khan Market community hall, summer shelter, all NA


def test_zero_is_a_real_reading():
    html = ('<td colspan="2">01/12/2026</td><td colspan="2">Average</td>'
            '<tr><td>1</td><td>001</td><td>A</td><td>10</td><td>ag</td><td>0</td><td>0</td><td>0</td><td>0</td></tr>')
    s = parse_occupancy(html)["shelters"][0]
    assert s["readings"] == [{"date": "2026-12-01", "day": 0, "night": 0}]


def test_shelter_list(list_html):
    L = parse_shelter_list(list_html)
    assert len(L) == 150
    assert any(e["phone"] for e in L)
    d = next(e for e in L if e["name"].startswith("Delhi Gate"))
    assert d["location"].startswith("Main Bazar")
    assert all(isinstance(e["serial"], int) for e in L)
    # staff names are not kept
    assert "Rai" not in str(L[0])


def test_imd(imd_xml):
    items = parse_imd_nowcast(imd_xml)
    assert len(items) > 50
    assert items[0]["district"] == "BAREILLY" and items[0]["type"] == "Dense Fog"
    assert not any(i["is_delhi"] for i in items)  # no Delhi warnings in the saved snapshot


def test_updated_date():
    assert parse_updated_date("Fri, 18 Dec, 2026 at 01:30:36 am") == "2026-12-18"
    assert parse_updated_date("") is None


def test_join_is_one_to_one(occupancy_html, list_html):
    ds = build_dataset(occupancy_html, list_html)
    assert ds["meta"]["list_matched"] <= ds["meta"]["list_entries"]
    addrs = [r["address"] for r in ds["shelters"] if r["address"]]
    assert len(addrs) <= ds["meta"]["list_matched"]  # some list entries have no location text
    nowcast = apply_asof(ds)
    assert len(nowcast) == 382
    keys = {"ns_code", "name", "type", "agency", "address", "phone", "lat", "lon", "geo_approx", "capacity_listed",
            "peak_seen", "avg_night", "last_night", "last_reported", "likely_room", "confidence", "stale", "history"}
    assert keys <= set(nowcast[0])
