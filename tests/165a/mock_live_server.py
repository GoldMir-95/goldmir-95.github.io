"""165-A: verify_live_deployment.py 스모크 검증기용 로컬 mock HTTP 서버.

Next.js 프로덕션 계약(`nextjs-app/src/app/api/**`)을 최소로 흉내 낸다.
- GET  /api/health                       → 200 {"ok": true, ...}
- GET  /sitemap.xml · /robots.txt        → 200
- GET  /data/lol/duo-synergy.json        → 200 duo-synergy 최소 형태
- GET  /data/lol/matchup-counters.json   → 200 matchup-counters 최소 형태
- GET  /data/game-data/silver-palace/account-optimizer.json → 200
- GET  /data/generated/patch-digest.json → 200
- GET  /data/tft/meta.json               → 200
- POST /api/events/search                → 202 (PII 차단 계약)
- GET  /api/overlay/v1/{game}            → 200 (<50KB, ETag) · If-None-Match 304 · 그 외 404

state 딕셔너리로 실패 모드를 끼워 검증기의 FAIL 판정을 시험한다.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# nextjs-app/src/lib/search.ts 의 PII_PATTERNS 와 같은 범주(12종)
PII_PATTERNS = (
    ("email", re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")),
    ("email_loose", re.compile(r"[a-z0-9._%+-]+\s*@\s*[a-z0-9-]+(?:\s*\.\s*[a-z]{2,})+", re.I)),
    ("url_scheme", re.compile(r"(?:https?://|www\.)", re.I)),
    ("url_any_scheme", re.compile(r"(?:https?|ftp|javascript|data)\s*:", re.I)),
    ("url_protocol_relative", re.compile(r"//[a-z0-9.-]+\.[a-z]{2,}", re.I)),
    ("url_domain_path", re.compile(r"\b[a-z0-9-]+\.(?:com|net|org|kr|co\.kr|io|gg|ly|me|tv|xyz|dev|app)/[^\s]*", re.I)),
    ("phone", re.compile(r"(?<![0-9])\+?[0-9](?:[-.\s()]{0,2}[0-9]){8,}")),
    ("phone_kr", re.compile(r"(?<![0-9])0[0-9]{1,2}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}(?![0-9])")),
    ("phone_kr_rep", re.compile(r"(?<![0-9])1[5-9][0-9]{2}[-.\s]?[0-9]{4}(?![0-9])")),
    ("rrn", re.compile(r"(?<![0-9])[0-9]{6}[- ]?[0-9]{7}(?![0-9])")),
    ("card", re.compile(r"(?<![0-9])(?:[0-9]{4}[- ]?){3}[0-9]{1,4}(?![0-9])")),
    ("long_id", re.compile(r"(?<![0-9])[0-9](?:[- ]?[0-9]){12,18}(?![0-9])")),
)
DATE_RE = re.compile(r"(?<![0-9])[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2}(?![0-9])")


def sanitize_query(raw: str) -> str | None:
    """Next.js sanitizeQuery 의 PII 계약 축약판: 걸리면 None, 아니면 80자 절단."""
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(raw or ""))
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None
    probe_phone = DATE_RE.sub(" ", text)
    for kind, pat in PII_PATTERNS:
        target = probe_phone if kind.startswith("phone") else text
        if pat.search(target):
            return None
    return text[:80].strip()


def _default_hub_docs() -> dict[str, dict]:
    return {
        "/data/lol/duo-synergy.json": {
            "schema_version": "1.0", "kind": "duo-synergy-ssot", "patch": "16.24",
            "duos": [{"id": "bot_duo:draven-thresh"}],
            "champion_reverse_index": {"Draven": {"champ_id": "Draven"}},
            "counts": {"total": 1},
        },
        "/data/lol/matchup-counters.json": {
            "schema_version": "1.0", "kind": "lol-matchup-counters-ssot", "patch": "16.24",
            "champions": [{"id": f"c{i}"} for i in range(173)],
            "counts": {"total": 173},
        },
        "/data/game-data/silver-palace/account-optimizer.json": {
            "schema_version": "1.0", "game": "silver-palace",
            "characters": [{"id": f"ch{i}"} for i in range(20)],
            "vitality": {"cap": 240},
        },
        "/data/generated/patch-digest.json": {
            "schema_version": "1.0", "generated_at": "2026-12-27T00:00:00+09:00",
            "decks": [], "patches": [],
        },
        "/data/tft/meta.json": {"schema_version": "1.0", "decks": [{"id": "d1"}]},
    }


def _default_overlay(game: str) -> dict:
    return {"schema_version": "1.0", "game": game, "etag": f'"{game}-v1"', "items": [{"id": "x"}]}


class MockState:
    """mock 서버 상태 — 테스트에서 실패 모드를 켠다."""

    def __init__(self) -> None:
        self.hub_docs = _default_hub_docs()
        self.health = {"status": 200, "body": {"ok": True, "status": "ok", "mode": "production_ready"}}
        self.sitemap_status = 200
        self.robots_status = 200
        self.overlays = {g: _default_overlay(g) for g in ("tft", "lol", "silver-palace")}
        self.overlay_override_bytes: dict[str, int] = {}
        self.overlay_omit_etag: set[str] = set()
        self.overlay_ignore_conditional = False
        self.unknown_game_status = 404
        self.pii_block_enabled = True
        self.pii_echo = False
        self.search_delay_s = 0.0
        self.requests: list[tuple[str, str]] = []
        self._lock = threading.Lock()


class MockLiveServer:
    def __init__(self, state: MockState | None = None):
        self.state = state or MockState()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        assert self._server is not None
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def start(self) -> "MockLiveServer":
        state = self.state

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, *args):  # noqa: D401 - 조용히
                return

            def _send(self, code: int, raw: bytes, ctype: str = "application/json; charset=utf-8",
                      headers: dict[str, str] | None = None) -> None:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                if raw:
                    self.wfile.write(raw)

            def _json(self, code: int, obj, headers: dict[str, str] | None = None) -> None:
                self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                           "application/json; charset=utf-8", headers)

            def do_GET(self):  # noqa: N802
                path = self.path.split("?", 1)[0]
                with state._lock:
                    state.requests.append(("GET", path))
                if path == "/api/health":
                    h = state.health
                    self._json(h["status"], h["body"])
                    return
                if path == "/sitemap.xml":
                    if state.sitemap_status != 200:
                        self._send(state.sitemap_status, b"error", "text/plain")
                        return
                    xml = ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                           '<url><loc>https://example.test/</loc></url></urlset>').encode("utf-8")
                    self._send(200, xml, "application/xml; charset=utf-8")
                    return
                if path == "/robots.txt":
                    if state.robots_status != 200:
                        self._send(state.robots_status, b"error", "text/plain")
                        return
                    self._send(200, b"User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: https://example.test/sitemap.xml\n",
                               "text/plain; charset=utf-8")
                    return
                if path in state.hub_docs:
                    self._json(200, state.hub_docs[path])
                    return
                if path.startswith("/api/overlay/v1/"):
                    game = path[len("/api/overlay/v1/"):]
                    if game not in state.overlays:
                        self._json(state.unknown_game_status,
                                   {"error": "unsupported_game" if state.unknown_game_status == 404 else "ok"})
                        return
                    if game in state.overlay_override_bytes:
                        size = state.overlay_override_bytes[game]
                        raw = b'{"pad":"' + b"x" * max(0, size - 10) + b'"}'
                        self._send(200, raw, headers={"ETag": f'"{game}-big"'})
                        return
                    body = json.dumps(state.overlays[game], ensure_ascii=False).encode("utf-8")
                    etag = f'"{hashlib.sha1(body).hexdigest()[:12]}"'
                    headers = {} if game in state.overlay_omit_etag else {"ETag": etag}
                    inm = self.headers.get("If-None-Match")
                    if inm and not state.overlay_ignore_conditional and inm == headers.get("ETag"):
                        self._send(304, b"", headers=headers)
                        return
                    self._send(200, body, headers=headers)
                    return
                self._send(404, b'{"error":"not_found"}', "application/json; charset=utf-8")

            def do_POST(self):  # noqa: N802
                path = self.path.split("?", 1)[0]
                with state._lock:
                    state.requests.append(("POST", path))
                if path != "/api/events/search":
                    self._send(404, b'{"error":"not_found"}', "application/json; charset=utf-8")
                    return
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                if state.search_delay_s:
                    time.sleep(state.search_delay_s)
                try:
                    payload = json.loads(raw.decode("utf-8"))
                except ValueError:
                    self._json(400, {"ok": False, "error": "invalid_json"})
                    return
                query = payload.get("query") if isinstance(payload, dict) else None
                if not isinstance(query, str):
                    self._json(400, {"ok": False, "error": "missing_query"})
                    return
                norm = sanitize_query(query)
                pii_blocked = query.strip() != "" and norm is None
                if not state.pii_block_enabled:
                    pii_blocked = False
                    norm = query.strip()[:80]
                results = payload.get("results", -1)
                zero = None if pii_blocked else (norm if results == 0 else None)
                body = {
                    "ok": True, "query_norm": norm, "pii_blocked": pii_blocked,
                    "results": results, "zero_result_query": zero,
                    "stored": False, "storage": "skipped",
                }
                if state.pii_echo:
                    body["echo"] = query
                self._json(202, body)

        class _Server(ThreadingHTTPServer):
            request_queue_size = 128  # 기본 5 — 동시 PII 요청 8스레드가 SYN 재시도로 1초씩 기다리지 않게
            daemon_threads = False    # server_close() 가 진행 중 요청 스레드를 기다린다

            def handle_error(self, request, client_address):  # noqa: D401 - 테스트 서버 로그 소음 제거
                import sys as _sys
                exc = _sys.exc_info()[1]
                if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
                    return
                return

        self._server = _Server(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None

    def __enter__(self) -> "MockLiveServer":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()
