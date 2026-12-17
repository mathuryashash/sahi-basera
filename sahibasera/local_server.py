"""Local server: the API plus the web/ folder on localhost:8000, bound to 127.0.0.1 (no CORS: same origin).

Run: python -m sahibasera.local_server [port]
"""
from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlparse

from .api import route
from .storage import LocalStorage

WEB = Path(__file__).resolve().parent.parent / "web"
STORAGE = LocalStorage()


STATIC_TYPES = {
    ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon",
}


def resolve_static(url_path: str) -> Path | None:
    """Map a URL path to a file under web/, or None. Only listed file types; never leaves web/."""
    root = WEB.resolve()
    f = (root / (unquote(url_path).lstrip("/") or "index.html")).resolve()
    if root not in f.parents or not f.is_file() or f.suffix.lower() not in STATIC_TYPES:
        return None
    return f


def build_static_table() -> dict[str, tuple[bytes, str]]:
    """Read every servable file under web/ once at start-up.

    Requests only pick a key from this table, so no request value ever reaches a file path.
    """
    root = WEB.resolve()
    table: dict[str, tuple[bytes, str]] = {}
    for f in root.rglob("*"):
        ctype = STATIC_TYPES.get(f.suffix.lower())
        if ctype and f.is_file():
            table["/" + f.relative_to(root).as_posix()] = (f.read_bytes(), ctype)
    if "/index.html" in table:
        table["/"] = table["/index.html"]
    return table


STATIC = build_static_table()


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _api(self, method: str) -> None:
        u = urlparse(self.path)
        body = None
        if method == "POST":
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except json.JSONDecodeError:
                return self._send(400, b'{"error":"invalid JSON"}', "application/json")
        status, payload = route(method, u.path, dict(parse_qsl(u.query)), body, STORAGE)
        self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        u = urlparse(self.path)
        if u.path.startswith("/api/"):
            return self._api("GET")
        hit = STATIC.get(unquote(u.path))
        if hit is None:
            return self._send(404, b"not found", "text/plain")
        self._send(200, *hit)

    def do_POST(self) -> None:
        self._api("POST")


def main(argv: list[str]) -> None:
    port = int(argv[1]) if len(argv) > 1 else 8000
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Sahi Basera local server: open localhost:{port} in a browser (127.0.0.1 only)")
    # Plain HTTP is deliberate here: this is the local dev server, bound to 127.0.0.1 only.
    # The deployed site is served over HTTPS by CloudFront (see infra/).
    srv.serve_forever()  # NOSONAR


if __name__ == "__main__":
    main(sys.argv)
