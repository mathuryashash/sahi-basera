"""Write web/sample_api/*.json from the real parsed data, using the same code as the API.

Usage: python scripts/make_sample_api.py
The web builder uses these files until the API is running. Nothing here is hand-written.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.pop("USE_BEDROCK", None)
os.environ.pop("POLLY_ENABLED", None)

from sahibasera import agent, service  # noqa: E402
from sahibasera.build_data import main as build  # noqa: E402
from sahibasera.storage import LocalStorage  # noqa: E402

build(["build_data"])
st = LocalStorage()
ds = st.get("dataset")
out = ROOT / "web" / "sample_api"
out.mkdir(parents=True, exist_ok=True)

QUESTION = "Where can I take 4 people near Kashmere Gate tonight?"
pt = agent.locate_from_text(ds, QUESTION)
if pt is None:
    raise SystemExit("no geocoded shelter matches the sample place name; run scripts/geocode.py first")
lat, lon = round(pt[0], 5), round(pt[1], 5)

samples = {
    "summary": service.summary(ds),
    "shelters": service.shelters(ds),
    "nearest": service.nearest(ds, lat, lon, 4),
    "alerts": service.alerts(st),
    "ask": agent.ask(ds, QUESTION, "en", lat, lon, with_audio=False),
    "ask_hi": agent.ask(ds, "कश्मीरी गेट के पास चार लोगों के लिए जगह कहाँ है?", "hi", lat, lon, with_audio=False),
}
for name, payload in samples.items():
    (out / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", name)
print("sample point", lat, lon, "| geocoded shelters:", sum(1 for s in samples["shelters"] if s["lat"] is not None))
