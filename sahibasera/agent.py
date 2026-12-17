"""The agent: Strands Agents SDK on Amazon Bedrock, with a deterministic fallback.

The model only picks tools and phrases the answer. Every number comes from a tool
result. If Bedrock is unreachable, or USE_BEDROCK is not "1", `ask()` runs
`fallback_answer()`, which uses the same tools with plain code and fixed templates
(mode = "fallback"). Tests and local runs use the fallback.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from . import service
from .polly import synthesize_to_url

# One place to change the model. Exact id to be confirmed when the AWS account works.
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "apac.amazon.nova-lite-v1:0")
BEDROCK_REGION = os.environ.get("AWS_REGION", "ap-south-1")
MAX_SHOWN = 5

SYSTEM_PROMPT = """You help outreach volunteers in Delhi find night shelters that likely have room.
Rules:
- Use the tools. Never state a number that did not come from a tool result.
- Say "likely room, last reported <date>, call first". Never say beds are free or available as a fact.
- A headcount is not a live bed count. Say so briefly.
- If a shelter is marked stale, say its data is old.
- Answer in the language asked (hi = Hindi in Devanagari, en = English). Keep it under 90 words.
- Give the shelter name, distance, likely room, last reported date and phone if there is one."""


class Tools:
    """The three tools. Each call is logged so the API can return tool_calls."""

    def __init__(self, ds: dict, asof: str | None = None, demo: bool = False):
        self.ds, self.asof, self.demo, self.calls = ds, asof, demo, []

    def nearest_shelters(self, lat: float, lon: float, people: int = 1) -> dict:
        self.calls.append({"name": "nearest_shelters", "args": {"lat": lat, "lon": lon, "people": people}})
        return service.nearest(self.ds, lat, lon, people, self.asof)

    def shelter_history(self, ns_code: str) -> dict:
        self.calls.append({"name": "shelter_history", "args": {"ns_code": ns_code}})
        return service.history(self.ds, ns_code, self.asof) or {"error": "unknown ns_code"}

    def active_alerts(self, district: str = "") -> dict:
        self.calls.append({"name": "active_alerts", "args": {"district": district}})
        a = service.demo_alerts() if self.demo else service.alerts()
        if district:
            a["items"] = [i for i in a["items"] if district.upper() in i["district"].upper()]
            a["active"] = bool(a["items"])
        return a


# ---------- deterministic fallback (no model) ----------

_DEVANAGARI = str.maketrans("०१२३४५६७८९", "0123456789")
_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
          "ten": 10, "ek": 1, "teen": 3, "char": 4, "paanch": 5, "एक": 1, "दो": 2, "तीन": 3,
          "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10}


def parse_people(question: str) -> int:
    q = question.translate(_DEVANAGARI).lower()
    m = re.search(r"\b(\d{1,3})\b", q)
    if m:
        return max(1, int(m.group(1)))
    for w, n in _WORDS.items():
        if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", q):
            return n
    return 1


_STOP = {"near", "shelter", "shelters", "where", "take", "people", "with", "room", "which", "find", "have",
         "tonight", "night", "family", "please", "about", "from", "that", "this", "nearby", "delhi", "four",
         "five", "three", "kids", "children"}


def _words(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()


def locate_from_text(ds: dict, question: str) -> tuple[float, float] | None:
    """Find a point from a place name by matching shelter names and addresses that have coordinates.

    Misspelt words are mapped to the closest word used in shelter names (difflib, cutoff 0.8).
    A match needs at least min(2, number of place words) matching words, so one common word
    such as "gate" cannot place a user on its own. Returns the mean position of the best
    matching shelters. No invented coordinates.
    """
    import difflib
    geo = [r for r in ds["shelters"] if r.get("lat") is not None]
    vocab = sorted({w for r in ds["shelters"] for w in _words(f"{r['name']} {r.get('address') or ''}") if len(w) > 3})
    toks = []
    for t in _words(question):
        if len(t) <= 3 or t in _STOP:
            continue
        if t not in vocab:
            close = difflib.get_close_matches(t, vocab, n=1, cutoff=0.8)
            t = close[0] if close else t
        toks.append(t)
    if not toks:
        return None
    best, best_n = [], 0
    for r in geo:
        words = set(_words(f"{r['name']} {r.get('address') or ''}"))
        n = sum(1 for t in toks if t in words)
        if n > best_n:
            best, best_n = [r], n
        elif n == best_n and n > 0:
            best.append(r)
    if not best or best_n < min(2, len(toks)):
        return None
    return (sum(r["lat"] for r in best) / len(best), sum(r["lon"] for r in best) / len(best))


# ---------- place dictionary: Hindi and English names of well-known Delhi places ----------

PLACES_PATH = Path(__file__).resolve().parent.parent / "data" / "delhi_places.json"
_NUKTA_ETC = str.maketrans({"\u093c": None, "\u0901": "\u0902", "\u200d": None, "\u200c": None})
_places_cache: list | None = None


def _norm_hi(text: str) -> str:
    """Lowercase, drop nukta and joiners, chandrabindu to anusvara, collapse spaces, so spelling variants match."""
    return re.sub(r"\s+", " ", text.translate(_NUKTA_ETC).lower()).strip()


def load_places() -> list[dict]:
    """Places from data/delhi_places.json (coordinates: OpenStreetMap Nominatim, see scripts/build_places.py)."""
    global _places_cache
    if _places_cache is None:
        doc = json.loads(PLACES_PATH.read_text(encoding="utf-8"))
        _places_cache = [{**p, "names": sorted({_norm_hi(n) for n in [p["en"], *p["hi"]]}, key=len, reverse=True)}
                         for p in doc["places"]]
    return _places_cache


def locate_place(question: str) -> tuple[float, float] | None:
    """Point of the first dictionary place named in the question, longest name wins. None if no place matches."""
    q = f" {_norm_hi(question)} "
    best, best_len = None, 0
    for p in load_places():
        for n in p["names"]:
            # ASCII names need word edges ("ito" must not match inside "kitoo"); Devanagari uses plain substring
            hit = (f" {n} " in re.sub(r"[^\w ]", " ", q)) if n.isascii() else (n in q)
            if hit and len(n) > best_len:
                best, best_len = p, len(n)
    return (best["lat"], best["lon"]) if best else None


def format_shelter(s: dict, lang: str) -> str:
    phone = f", {s['phone']}" if s.get("phone") else ""
    if lang == "hi":
        old = " (पुराना डेटा)" if s["stale"] else ""
        return (f"{s['name']}, {s['distance_km']} किमी, संभावित जगह {s['likely_room']} लोग, "
                f"आख़िरी रिपोर्ट {s['last_reported']}{old}{phone}")
    old = " (old data)" if s["stale"] else ""
    return (f"{s['name']}, {s['distance_km']} km, likely room for {s['likely_room']}, "
            f"last reported {s['last_reported']}{old}{phone}")


def fallback_answer(ds: dict, question: str, lang: str, lat=None, lon=None, asof=None, demo=False) -> dict:
    """Deterministic path: no model. Fixed templates over tool results.

    A place named in the question wins over the map position sent by the browser, because the
    browser always sends some position (central Delhi by default) while a typed place is deliberate.
    """
    tools = Tools(ds, asof, demo)
    pt = locate_place(question) or (locate_from_text(ds, question) if lat is None or lon is None else None)
    if pt:
        lat, lon = pt
    if lat is None or lon is None:
        msg = ("मुझे जगह समझ नहीं आई। कृपया अपनी लोकेशन चुनें या इलाके का नाम लिखें।" if lang == "hi"
               else "I could not place that location. Please share your location or name a locality.")
        return {"answer": msg, "lang": lang, "audio_url": None, "shelters": [], "tool_calls": [], "mode": "fallback"}
    people = parse_people(question)
    res = tools.nearest_shelters(lat, lon, people)
    alert = tools.active_alerts()
    top = res["shelters"][:3]
    if not top:
        body = ("आस-पास कोई शेल्टर नहीं मिला जहाँ जगह की संभावना हो।" if lang == "hi"
                else "No nearby shelter shows likely room.")
    elif lang == "hi":
        body = (f"{people} लोगों के लिए पास के शेल्टर: " + "; ".join(format_shelter(s, lang) for s in top)
                + "। यह गिनती का अनुमान है, खाली बिस्तर नहीं। पहले फ़ोन करें।")
    else:
        body = (f"Nearest shelters for {people} people: " + "; ".join(format_shelter(s, lang) for s in top)
                + ". This is a headcount estimate, not free beds. Call first.")
    if alert["active"]:
        body += (" IMD चेतावनी सक्रिय है: " if lang == "hi" else " IMD warning active: ") + alert["items"][0]["type"]
    return {"answer": body, "lang": lang, "audio_url": None, "shelters": top,
            "tool_calls": tools.calls, "mode": "fallback"}


# ---------- Strands on Bedrock ----------

def bedrock_answer(ds: dict, question: str, lang: str, lat=None, lon=None, asof=None, demo=False) -> dict:
    """Run the Strands agent. Raises on any failure; the caller falls back."""
    from strands import Agent, tool
    from strands.models import BedrockModel

    tools = Tools(ds, asof, demo)
    seen: list[dict] = []

    @tool
    def nearest_shelters(lat: float, lon: float, people: int = 1) -> dict:
        """Find the nearest shelters with likely room tonight for a group of people."""
        r = tools.nearest_shelters(lat, lon, people)
        seen.extend(r["shelters"])
        return r

    @tool
    def shelter_history(ns_code: str) -> dict:
        """Nightly headcount history and estimate for one shelter by NS code."""
        return tools.shelter_history(ns_code)

    @tool
    def active_alerts(district: str = "") -> dict:
        """Active IMD cold wave and fog warnings for Delhi."""
        return tools.active_alerts(district)

    model = BedrockModel(model_id=BEDROCK_MODEL_ID, region_name=BEDROCK_REGION, temperature=0.2)
    agent = Agent(model=model, tools=[nearest_shelters, shelter_history, active_alerts],
                  system_prompt=SYSTEM_PROMPT, callback_handler=None)
    where = f" The user is at lat {lat}, lon {lon}." if lat is not None and lon is not None else ""
    out = agent(f"[lang={lang}]{where} {question}")
    return {"answer": str(out).strip(), "lang": lang, "audio_url": None, "shelters": seen[:MAX_SHOWN],
            "tool_calls": tools.calls, "mode": "bedrock"}


def ask(ds: dict, question: str, lang: str = "en", lat=None, lon=None, asof=None, with_audio: bool = True,
        demo: bool = False) -> dict:
    """Entry point for POST /api/ask."""
    lang = "hi" if lang == "hi" else "en"
    result = None
    if os.environ.get("USE_BEDROCK") == "1":
        try:
            result = bedrock_answer(ds, question, lang, lat, lon, asof, demo)
        except Exception as e:  # any Bedrock/Strands trouble: use the deterministic path
            print("bedrock failed, using fallback:", type(e).__name__, e)
    if result is None:
        result = fallback_answer(ds, question, lang, lat, lon, asof, demo)
    if with_audio:
        result["audio_url"] = synthesize_to_url(result["answer"], lang)
    return result
