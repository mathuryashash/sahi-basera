"""Parsers for the public DUSIB pages and the IMD nowcast feed.

Pure functions: text in, plain dicts out. No network, no AI.
"""
from __future__ import annotations

import html as htmllib
import re
import xml.etree.ElementTree as ET
from datetime import datetime

_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
_CELL = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")
_DATE_HDR = re.compile(r"colspan=\"2\"[^>]*>\s*(\d{2})/(\d{2})/(\d{4})\s*<", re.I)
_UPDATED = re.compile(r"Updated on\s*(.*?)\s*<", re.S | re.I)


def _text(cell: str) -> str:
    t = _TAG.sub("", cell.replace("&nbsp;", " "))
    return re.sub(r"\s+", " ", htmllib.unescape(t)).strip()


def _cells(row: str) -> list[str]:
    return [_text(c) for c in _CELL.findall(row)]


def _count(v: str) -> int | None:
    """A headcount cell: integer, or None for NA / blank."""
    v = v.strip()
    return int(v) if v.isdigit() else None


def parse_occupancy(html_text: str) -> dict:
    """Parse the DUSIB occupancy report.

    Returns {source_updated_text, dates: [iso], shelters: [row], summary: {...}}
    where row = {serial, ns_code, name, type, capacity, agency, readings:[{date, day, night}]}.
    Cells shown as NA become None. A date with None for both day and night is
    "not reported", and is dropped from readings.
    """
    m = _UPDATED.search(html_text)
    updated = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    dates = [f"{y}-{mo}-{d}" for d, mo, y in _DATE_HDR.findall(html_text)]
    n = len(dates)
    shelters: list[dict] = []
    current_type = ""
    summary: dict = {}
    for row in _ROW.findall(html_text):
        c = _cells(row)
        if len(c) == 1 and c[0]:
            # section heading row, e.g. "RCC BUILDING"
            if "Shelter Type" not in c[0]:
                current_type = c[0]
            continue
        if len(c) >= 2 and c[2:3] == ["Occupancy Summary"]:
            summary["listed_capacity"] = _count(c[3])
        if len(c) >= 2 and c[2:3] == ["Report Received"]:
            summary["reports_per_date"] = dict(zip(dates, [_count(x) for x in c[5:5 + 2 * n:2]]))
        # a shelter row: serial, code, name, capacity, agency, 2n counts, 2 avg
        if len(c) == 5 + 2 * n + 2 and c[0].isdigit() and c[1].isdigit():
            readings = []
            for i, d in enumerate(dates):
                day, night = _count(c[5 + 2 * i]), _count(c[6 + 2 * i])
                if day is None and night is None:
                    continue
                readings.append({"date": d, "day": day, "night": night})
            shelters.append({
                "serial": int(c[0]),
                "ns_code": c[1],
                "name": c[2],
                "type": current_type.title(),
                "capacity": int(c[3]) if c[3].isdigit() else 0,
                "agency": c[4],
                "readings": readings,
            })
    return {"source_updated_text": updated, "dates": dates, "shelters": shelters, "summary": summary}


_PHONE = re.compile(r"(?<!\d)(?:0)?(\d{10})(?!\d)")


def parse_shelter_list(html_text: str) -> list[dict]:
    """Parse the DUSIB shelter list: name, location, agency, public phone numbers.

    Only phone numbers are kept (as published). Staff names are dropped.
    """
    out = []
    for row in _ROW.findall(html_text):
        c = _cells(row)
        if len(c) < 5 or not c[0].isdigit():
            continue
        name, loc, agency = c[1], c[2], c[3]
        contact = " ".join(c[4:])
        phones = []
        for p in _PHONE.findall(contact):
            if p not in phones:
                phones.append(p)
        loc = "" if set(loc) <= set("-\u2013\u2014 ") else loc
        out.append({
            "serial": int(c[0]), "name": name.strip(" ,"), "location": loc.strip(" ,"),
            "agency": agency, "phone": " / ".join(phones) if phones else None,
        })
    return out


_DELHI_WORDS = ("DELHI", "SHAHDARA", "DWARKA", "ROHINI")


def parse_imd_nowcast(xml_text: str) -> list[dict]:
    """Parse the IMD district nowcast RSS into alert items.

    Returns every item (all districts) as {district, type, issued_at, onset,
    expires, text, is_delhi}. Filtering for Delhi happens in the caller.
    """
    root = ET.fromstring(xml_text.encode("utf-8") if isinstance(xml_text, str) else xml_text)
    items = []
    for it in root.iter("item"):
        district = (it.findtext("title") or "").strip()
        desc = (it.findtext("description") or "")
        text = ", ".join(p.strip() for p in desc.replace("\n", ",").split(",") if p.strip())
        items.append({
            "district": district,
            "type": text or "Nowcast",
            "issued_at": (it.findtext("sent") or "").strip(),
            "onset": (it.findtext("Onset") or "").strip(),
            "expires": (it.findtext("Expires") or "").strip(),
            "text": text,
            "is_delhi": any(w in district.upper() for w in _DELHI_WORDS),
        })
    return items


def parse_updated_date(updated_text: str) -> str | None:
    """'Fri, 18 Dec, 2026 at 01:30:36 am' -> '2026-12-18'."""
    m = re.search(r"(\d{1,2})\s+([A-Za-z]{3}),?\s+(\d{4})", updated_text or "")
    if not m:
        return None
    return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %b %Y").date().isoformat()
