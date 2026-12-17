"""Storage adapter: one interface, a local JSON-file backend and an AWS backend (S3 + DynamoDB)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Protocol

ROOT = Path(__file__).resolve().parent.parent


class Storage(Protocol):
    def get(self, key: str) -> dict | list | None: ...
    def put(self, key: str, value) -> None: ...
    def put_raw(self, key: str, body: bytes, content_type: str = "text/html") -> None: ...


class LocalStorage:
    """JSON files under data/store/. Keys like 'dataset' -> data/store/dataset.json."""

    def __init__(self, base: Path | None = None):
        self.base = Path(base) if base else ROOT / "data" / "store"
        self.base.mkdir(parents=True, exist_ok=True)

    def get(self, key):
        p = self.base / f"{key}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def put(self, key, value):
        (self.base / f"{key}.json").write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")

    def put_raw(self, key, body, content_type="text/html"):
        p = ROOT / "data" / "snapshots" / key
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)


class AwsStorage:
    """Dataset as one DynamoDB item per key (JSON string), raw snapshots in S3.

    The dataset is ~0.5 MB, over the 400 KB item limit, so it is chunked
    across items key#0, key#1, ... Table: partition key `pk` (string).
    """

    CHUNK = 300_000

    def __init__(self, table: str | None = None, bucket: str | None = None):
        import boto3  # imported lazily so local mode needs no AWS libs
        self.table = boto3.resource("dynamodb").Table(table or os.environ["TABLE_NAME"])
        self.s3 = boto3.client("s3")
        self.bucket = bucket or os.environ["BUCKET_NAME"]

    def get(self, key):
        head = self.table.get_item(Key={"pk": f"{key}#meta"}).get("Item")
        if not head:
            return None
        parts = [self.table.get_item(Key={"pk": f"{key}#{i}"})["Item"]["body"] for i in range(int(head["chunks"]))]
        return json.loads("".join(parts))

    def put(self, key, value):
        s = json.dumps(value, ensure_ascii=False)
        chunks = [s[i:i + self.CHUNK] for i in range(0, len(s), self.CHUNK)] or [""]
        for i, c in enumerate(chunks):
            self.table.put_item(Item={"pk": f"{key}#{i}", "body": c})
        self.table.put_item(Item={"pk": f"{key}#meta", "chunks": len(chunks)})

    def put_raw(self, key, body, content_type="text/html"):
        self.s3.put_object(Bucket=self.bucket, Key=f"snapshots/{key}", Body=body, ContentType=content_type)


def get_storage() -> Storage:
    """AWS backend when TABLE_NAME is set (Lambda), else local files."""
    return AwsStorage() if os.environ.get("TABLE_NAME") else LocalStorage()
