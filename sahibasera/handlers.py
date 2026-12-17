"""AWS Lambda entry points: api, agent, ingest (nightly), imd (every 30 minutes).

All read TABLE_NAME and BUCKET_NAME from the environment (set by the CDK stack).
"""
from __future__ import annotations

import base64
import json
import urllib.request
from datetime import datetime, timedelta, timezone

from .api import route
from .dataset import build_dataset
from .geo import load_cache
from .parser import parse_imd_nowcast
from .storage import get_storage

IST = timezone(timedelta(hours=5, minutes=30))
UA = "Mozilla/5.0 (compatible; sahi-basera/0.1; +https://github.com/mathuryashash/sahi-basera)"
OCCUPANCY_URL = "https://delhishelterboard.in/occupancy-report/index-dt.php"
LIST_URL = "https://delhishelterboard.in/main/?page_id=2100"
IMD_URL = "https://mausam.imd.gov.in/imd_latest/contents/dist_nowcast_rss.php"


def _fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def _response(status: int, payload) -> dict:
    return {"statusCode": status, "headers": {"Content-Type": "application/json; charset=utf-8"},
            "body": json.dumps(payload, ensure_ascii=False)}


def api_handler(event, context=None):
    """API Gateway HTTP API (payload v2) -> router. Handles /api/summary, shelters, nearest, alerts, ask."""
    method = event["requestContext"]["http"]["method"]
    body = event.get("body")
    if body and event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    try:
        parsed = json.loads(body) if body else None
    except json.JSONDecodeError:
        return _response(400, {"error": "invalid JSON"})
    status, payload = route(method, event.get("rawPath", "/"), event.get("queryStringParameters") or {}, parsed)
    return _response(status, payload)


# The agent Lambda is the same router with Bedrock and Polly switched on by environment variables.
agent_handler = api_handler


def ingest_handler(event=None, context=None):
    """Nightly: fetch DUSIB once, save raw snapshots to S3, rebuild the dataset in DynamoDB."""
    storage = get_storage()
    stamp = datetime.now(IST).strftime("%Y-%m-%d")
    occ, lst = _fetch(OCCUPANCY_URL), _fetch(LIST_URL)
    storage.put_raw(f"dusib_occupancy_{stamp}.html", occ)
    storage.put_raw(f"dusib_shelter_list_{stamp}.html", lst)
    ds = build_dataset(occ.decode("utf-8", "replace"), lst.decode("utf-8", "replace"), load_cache())
    ds["meta"]["fetched_at"] = datetime.now(IST).isoformat(timespec="seconds")
    storage.put("dataset", ds)
    return {"shelters": len(ds["shelters"]), "fetched_at": ds["meta"]["fetched_at"]}


def imd_handler(event=None, context=None):
    """Every 30 minutes: fetch the IMD nowcast RSS once and store the parsed items."""
    storage = get_storage()
    xml = _fetch(IMD_URL)
    stamp = datetime.now(IST).strftime("%Y-%m-%d")
    storage.put_raw(f"imd_nowcast_{stamp}.xml", xml, "application/xml")
    items = parse_imd_nowcast(xml.decode("utf-8", "replace"))
    storage.put("imd_items", items)
    return {"items": len(items), "delhi": sum(1 for i in items if i["is_delhi"])}
