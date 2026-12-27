#!/usr/bin/env python3
"""169-A: NEXA 장애 시나리오별 자동 복구 검증기 (4대 시나리오).

외부 네트워크·자격증명 없이, 임시 디렉터리와 모킹만으로 실제 저장소 모듈에 대고
장애 → 폴백/가드 동작을 결정적으로 재현한다.

    python3 scripts/test_disaster_recovery.py                 # 전체 4종 실행(텍스트 리포트)
    python3 scripts/test_disaster_recovery.py --json          # 기계가 읽는 JSON 리포트
    python3 scripts/test_disaster_recovery.py --only sheets_503_timeout
    python3 scripts/test_disaster_recovery.py --list

시나리오
  1. sheets_503_timeout
       Google Sheets API 503 · 타임아웃 → `scripts/cms_cache_sim.py` 의 TTL 300초 캐시가
       마지막 성공 행을 Stale 캐시로 계속 서빙(경고 `stale_cache_fallback`)하고,
       업스트림 복구 후 정상 갱신되는지 확인.
  2. supabase_500_search_fallback
       Supabase 500 · 타임아웃 → `/api/events/search` 가 5xx 대신 202 안전 폴백
       (`stored:false`, `storage:"error"`)을 돌려주고, 정적 검색 UI 는 Supabase 와
       무관하게 계속 결과를 내는지(무중단 계약) 소스 계약 + 로컬 mock HTTP 로 확인.
  3. corrupt_json_build_guard
       손상 JSON 주입 → `scripts/build.py` 의 빌드 가드(`copy_pr274_meta_data` ·
       `load_json`)가 exit != 0 (`die()` → SystemExit(1))으로 빌드를 차단하고
       손상 파일을 dist 로 복사하지 않는지 확인(임시 루트/ dist).
  4. overlay_50kb_overflow
       오버레이 번들이 50KB(51,200 bytes) 이상 → `scripts/build_overlay_bundle.py`
       가 BundleBuildError 로 실패하고 CLI 가 exit 1 로 멈추며 파일을 쓰지 않는지
       임시 루트에 입력을 복사해 페이로드를 부풀려 확인.

종료 코드: 4/4 PASS → 0 · 하나라도 FAIL → 1 · 잘못된 옵션 → 2
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
OVERLAY_MAX_BYTES = 50 * 1024  # 51,200 bytes — "응답 < 50KB" 계약

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


# --------------------------------------------------------------------------- #
# 공통 기록·판정 도우미
# --------------------------------------------------------------------------- #
class ScenarioFailure(AssertionError):
    """시나리오 체크 중 하나 이상이 실패했을 때 체크 목록·근거를 함께 나른다."""

    def __init__(self, message: str, checks: list[dict], facts: dict[str, Any]):
        super().__init__(message)
        self.checks = checks
        self.facts = facts


class Checks:
    """시나리오 1개분 체크 목록 + 실측 사실(facts) 수집기."""

    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []
        self.facts: dict[str, Any] = {}

    def check(self, ok: bool, name: str, detail: Any = "") -> bool:
        self.items.append({"ok": bool(ok), "name": name, "detail": "" if detail is None else str(detail)})
        return bool(ok)

    def finish(self) -> dict[str, Any]:
        bad = [c for c in self.items if not c["ok"]]
        if bad:
            msg = "; ".join(f"{c['name']} ({c['detail']})" for c in bad)[:1500]
            raise ScenarioFailure(msg, self.items, self.facts)
        return {"checks": self.items, "facts": self.facts}


def _raise(exc: BaseException):
    raise exc


# --------------------------------------------------------------------------- #
# ① Google Sheets API 503/타임아웃 → Stale 캐시 폴백
# --------------------------------------------------------------------------- #
def scenario_sheets_503_timeout() -> dict[str, Any]:
    import cms_cache_sim as cms

    c = Checks()
    sheet_v1 = [
        {
            "status": "published", "slug": "cafe-quest", "title": "카페 미션", "aliases": "ㅋㅍㅁㅅ",
            "next_action": "카페로 이동", "location_or_requirement": "노바시티 카페",
            "steps": "1. 카페 방문\n2. 대화", "game_version": "1.0",
            "verified_at": "2026-12-27", "source_url": "https://example.invalid/mission",
        },
        {
            "status": "draft", "slug": "draft-only", "title": "초안", "aliases": "",
            "next_action": "-", "location_or_requirement": "-", "steps": "-",
            "game_version": "1.0", "verified_at": "2026-12-27", "source_url": "",
        },
    ]
    sheet_v2 = [dict(sheet_v1[0], title="카페 미션 — 복구 후 갱신")]

    state: dict[str, Any] = {"fail": None, "rows": sheet_v1}

    def fetch_rows(now: float):
        if state["fail"] is not None:
            raise state["fail"]
        return state["rows"]

    ttl = int(cms.TTL_SECONDS)
    cache = cms.SheetCmsCache(fetch_rows)

    r_fresh = cache.get(0)
    r_hit = cache.get(ttl - 1)  # 299초 — 아직 신선

    state["fail"] = RuntimeError("Google Sheets API 503 Service Unavailable")
    r_503 = cache.get(ttl)  # 300초 — 만료 + 업스트림 503

    state["fail"] = TimeoutError("Google Sheets API request timed out after 10s")
    r_timeout = cache.get(ttl + 1)

    state["fail"] = None
    state["rows"] = sheet_v2
    r_recover = cache.get(ttl + 2)

    cold = cms.SheetCmsCache(lambda now: _raise(RuntimeError("503 Service Unavailable")))
    r_cold = cold.get(0)

    c.facts.update({
        "ttl_seconds": ttl,
        "fresh_source": r_fresh.source,
        "fresh_rows": len(r_fresh.rows),
        "cache_hit_source": r_hit.source,
        "cache_hit_upstream_called": r_hit.upstream_called,
        "stale_503_source": r_503.source,
        "stale_503_warning": r_503.warning,
        "stale_503_rows": [row.get("slug") for row in r_503.rows],
        "stale_503_error": r_503.error,
        "stale_503_fetched_at": r_503.fetched_at,
        "stale_503_cache_age": r_503.cache_age,
        "stale_timeout_source": r_timeout.source,
        "stale_timeout_warning": r_timeout.warning,
        "stale_timeout_error": r_timeout.error,
        "upstream_calls_after_failures": r_timeout.upstream_calls,
        "recovery_source": r_recover.source,
        "recovery_title": r_recover.rows[0].get("title") if r_recover.rows else None,
        "recovery_fetched_at": r_recover.fetched_at,
        "cold_start_source": r_cold.source,
        "cold_start_warning": r_cold.warning,
        "cold_start_rows": len(r_cold.rows),
    })

    c.check(ttl == 300, "TTL 300초", f"TTL_SECONDS={ttl}")
    c.check(r_fresh.source == "fresh" and r_fresh.upstream_calls == 1, "정상 최초 조회 → fresh",
            f"source={r_fresh.source}, calls={r_fresh.upstream_calls}")
    c.check([r.get("slug") for r in r_fresh.rows] == ["cafe-quest"],
            "published 행만 노출(draft 제외)", [r.get("slug") for r in r_fresh.rows])
    c.check(r_hit.source == "cache" and not r_hit.upstream_called and r_hit.upstream_calls == 1,
            "TTL 안 캐시 히트 — 업스트림 0회", f"source={r_hit.source}, called={r_hit.upstream_called}")
    c.check(r_503.source == "stale" and r_503.stale and r_503.warning == cms.WARN_STALE_FALLBACK,
            "503 시 Stale 캐시 폴백", f"source={r_503.source}, warning={r_503.warning}")
    c.check([r.get("slug") for r in r_503.rows] == ["cafe-quest"],
            "503 시 마지막 성공 행 보존", [r.get("slug") for r in r_503.rows])
    c.check("503" in (r_503.error or ""), "503 오류 원인 기록", r_503.error)
    c.check(r_503.fetched_at == 0 and r_503.cache_age == ttl,
            "Stale 폴백은 fetched_at 을 유지(다음 조회 재시도)", f"fetched_at={r_503.fetched_at}, age={r_503.cache_age}")
    c.check(r_timeout.source == "stale" and r_timeout.stale
            and r_timeout.warning == cms.WARN_STALE_FALLBACK,
            "타임아웃 시 Stale 캐시 폴백", f"source={r_timeout.source}, warning={r_timeout.warning}")
    c.check("TimeoutError" in (r_timeout.error or ""), "타임아웃 오류 원인 기록", r_timeout.error)
    c.check(r_timeout.upstream_calls == 3, "실패 뒤에도 매 조회 업스트림 재시도", f"calls={r_timeout.upstream_calls}")
    c.check(r_recover.source == "fresh" and r_recover.rows
            and r_recover.rows[0].get("title") == "카페 미션 — 복구 후 갱신",
            "업스트림 복구 → 새 데이터로 정상 갱신", f"source={r_recover.source}")
    c.check(r_cold.source == "empty" and r_cold.warning == cms.WARN_COLD_START_FAILURE
            and r_cold.rows == [],
            "콜드 스타트 실패 → 예외 없이 빈 목록 폴백", f"source={r_cold.source}, warning={r_cold.warning}")
    return c.finish()


# --------------------------------------------------------------------------- #
# ② Supabase 500 → 검색 UI 무중단 폴백 계약
# --------------------------------------------------------------------------- #
ANALYTICS_TS = ROOT / "nextjs-app" / "src" / "lib" / "analytics.ts"
SEARCH_ROUTE_TS = ROOT / "nextjs-app" / "src" / "app" / "api" / "events" / "search" / "route.ts"
STATIC_SEARCH_JS = ROOT / "site" / "static" / "js" / "search.js"

STATIC_SEARCH_INDEX = [
    {"title": "원신 코드", "url": "/codes/", "keywords": ["원신", "코드"]},
    {"title": "실버 팰리스 금고", "url": "/silver-palace/", "keywords": ["실버 팰리스", "금고"]},
    {"title": "LoL 증바람 등급", "url": "/lol/", "keywords": ["롤", "증바람", "등급"]},
]


def _slice_between(text: str, start: str, end: str) -> str:
    i = text.find(start)
    if i < 0:
        return ""
    j = text.find(end, i + len(start))
    return text[i:] if j < 0 else text[i:j]


def _start_search_mock_server() -> tuple[ThreadingHTTPServer, str, dict[str, Any]]:
    """로컬 mock HTTP — Supabase(500/지연) + `/api/events/search` 계약 + 정적 검색 색인."""
    state: dict[str, Any] = {"supabase_calls": 0, "hang_s": 3.0}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # noqa: D401 — 조용히
            pass

        def _send(self, code: int, payload: Any) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_GET(self):  # noqa: N802
            if self.path.split("?")[0] == "/assets/search-index.json":
                self._send(200, {"entries": STATIC_SEARCH_INDEX})
            else:
                self._send(404, {"error": "not_found"})

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except (ValueError, UnicodeDecodeError):
                self._send(400, {"error": "invalid_json"})
                return
            path = self.path.split("?")[0]

            if path == "/rest/v1/search_events":
                # mock Supabase — 장애 주입: 500(기본) 또는 hang=1 이면 지연(타임아웃 유발)
                state["supabase_calls"] += 1
                if "hang=1" in self.path:
                    time.sleep(float(state["hang_s"]))
                    self._send(500, {"message": "internal_error"})
                else:
                    self._send(500, {"message": "internal_error", "code": "500"})
                return

            if path == "/api/events/search":
                # route.ts + analytics.ts 계약의 파이썬 미러:
                #   Supabase 실패는 절대 5xx 로 새지 않고 202 + stored:false + storage:"error".
                query = str(body.get("query") or "").strip()
                if not query:
                    self._send(400, {"ok": False, "error": "missing_query"})
                    return
                simulate_timeout = body.get("simulate") == "timeout"
                supa_path = "/rest/v1/search_events" + ("?hang=1" if simulate_timeout else "")
                req = urllib.request.Request(
                    f"http://127.0.0.1:{state['port']}{supa_path}",
                    data=json.dumps({"query_norm": query[:80]}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=0.4 if simulate_timeout else 1.5) as resp:
                        resp.read()
                        record = {"stored": True, "storage": "supabase", "error_code": None}
                except urllib.error.HTTPError as exc:
                    record = {"stored": False, "storage": "error",
                              "error_code": f"supabase_http_{exc.code}"}
                except (TimeoutError, socket.timeout):
                    record = {"stored": False, "storage": "error", "error_code": "supabase_timeout"}
                except urllib.error.URLError as exc:
                    is_timeout = isinstance(getattr(exc, "reason", None), (TimeoutError, socket.timeout))
                    record = {"stored": False, "storage": "error",
                              "error_code": "supabase_timeout" if is_timeout else "supabase_error"}
                self._send(202, {
                    "ok": True, "query_norm": query[:80], "pii_blocked": False,
                    "stored": record["stored"], "storage": record["storage"],
                    "error_code": record["error_code"],
                })
                return

            self._send(404, {"error": "not_found"})

    class QuietServer(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, request, client_address):  # noqa: D401 — 의도된 끊김은 무시
            pass

    server = QuietServer(("127.0.0.1", 0), Handler)
    state["port"] = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{state['port']}", state


def _http_json(url: str, payload: Any | None = None, timeout: float = 5.0) -> tuple[int, dict]:
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"},
        method="GET" if payload is None else "POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            body = json.loads(raw)
        except ValueError:
            body = {"raw": raw}
        return exc.code, body


def _static_search_ui(base: str, query: str, timeout: float = 1.0) -> tuple[int, list[dict], float]:
    """정적 검색 UI 미러 — 색인을 HTTP 로 받아 브라우저에서 로컬 필터(서버/DB 무관)."""
    t0 = time.monotonic()
    status, body = _http_json(f"{base}/assets/search-index.json", None, timeout)
    entries = body.get("entries") or []
    hits = [e for e in entries
            if query in str(e.get("title", "")) or any(query in str(k) for k in e.get("keywords", []))]
    return status, hits, (time.monotonic() - t0) * 1000.0


def scenario_supabase_500_search_fallback() -> dict[str, Any]:
    c = Checks()

    analytics = ANALYTICS_TS.read_text(encoding="utf-8")
    route = SEARCH_ROUTE_TS.read_text(encoding="utf-8")
    search_js = STATIC_SEARCH_JS.read_text(encoding="utf-8")

    record_body = _slice_between(analytics, "export async function recordSearchEvent",
                                 "export async function recordPageView")
    catch_part = record_body[record_body.find("catch (error)"):] if "catch (error)" in record_body else ""

    c.check("export const ANALYTICS_TIMEOUT_MS = 1500" in analytics,
            "analytics.ts 수집 타임아웃 상한 1500ms", "ANALYTICS_TIMEOUT_MS = 1500")
    c.check("try {" in record_body and "withTimeout(insertSearchEvent(input)" in record_body,
            "recordSearchEvent 가 try 안에서 Supabase INSERT 를 타임아웃과 함께 실행",
            "try + withTimeout(insertSearchEvent(input), …)")
    c.check("stored: false, storage: \"error\"" in catch_part,
            "recordSearchEvent catch → {stored:false, storage:'error'} 안전 폴백",
            catch_part.strip().splitlines()[0] if catch_part.strip() else "catch 없음")
    c.check("throw" not in catch_part.split("}")[0], "recordSearchEvent catch 에서 예외 재던짐 없음",
            "throw 없음")

    c.check("const record = await recordSearchEvent({" in route,
            "route.ts 가 recordSearchEvent 결과를 사용(직접 Supabase 호출 없음)",
            "recordSearchEvent 호출 확인")
    c.check("createServiceRoleClient" not in route and ".from(" not in route,
            "검색 이벤트 라우트가 Supabase 클라이언트를 직접 만들지 않음", "직접 호출 0건")
    c.check("stored: record.stored" in route and "storage: record.storage" in route,
            "응답이 record.{stored,storage} 를 그대로 반영", "stored/storage 매핑")
    c.check("return NextResponse.json(response, { status: 202, headers: NO_STORE });" in route,
            "정상·저장 실패 모두 202 로 응답", "status: 202")
    c.check(route.count("fail(500") == 1,
            "5xx 경로는 예상 밖 외부 예외 1곳뿐(Supabase 장애는 500 아님)", f"fail(500)={route.count('fail(500')}")

    low_js = search_js.lower()
    c.check("supabase" not in low_js, "정적 검색 UI(search.js)는 Supabase 의존 0", "supabase 문자열 없음")
    c.check("function runQuery" in search_js and "load()" in search_js,
            "정적 검색 UI 는 정적 색인만으로 검색(runQuery → load)", "runQuery/load 확인")

    server, base, state = _start_search_mock_server()
    try:
        # ① Supabase 500 — 검색 이벤트 API 는 202 안전 폴백
        t0 = time.monotonic()
        status_500, body_500 = _http_json(f"{base}/api/events/search",
                                          {"query": "원신", "results": 1})
        elapsed_500_ms = (time.monotonic() - t0) * 1000.0

        # ② Supabase 500 상태에서 정적 검색 UI 는 정상 결과
        ui_status, ui_hits, ui_ms = _static_search_ui(base, "원신")

        # ③ Supabase 타임아웃 — 타임아웃 상한 안에 202 로 빠르게 끝나는지
        t0 = time.monotonic()
        status_timeout, body_timeout = _http_json(
            f"{base}/api/events/search", {"query": "금고", "rules": 0, "simulate": "timeout"})
        elapsed_timeout_ms = (time.monotonic() - t0) * 1000.0
    finally:
        server.shutdown()
        server.server_close()

    c.facts.update({
        "api_status_when_supabase_500": status_500,
        "api_body_when_supabase_500": body_500,
        "api_elapsed_ms_when_500": round(elapsed_500_ms, 1),
        "static_search_status_when_500": ui_status,
        "static_search_titles_when_500": [h.get("title") for h in ui_hits],
        "static_search_elapsed_ms_when_500": round(ui_ms, 1),
        "api_status_when_supabase_timeout": status_timeout,
        "api_body_when_supabase_timeout": body_timeout,
        "api_elapsed_ms_when_timeout": round(elapsed_timeout_ms, 1),
        "supabase_mock_calls": state["supabase_calls"],
    })

    c.check(status_500 == 202, "Supabase 500 → /api/events/search 202 (5xx 아님)", f"status={status_500}")
    c.check(body_500.get("ok") is True and body_500.get("stored") is False
            and body_500.get("storage") == "error"
            and str(body_500.get("error_code", "")).startswith("supabase_http_500"),
            "Supabase 500 → {ok:true, stored:false, storage:'error', error_code:'supabase_http_500'}",
            body_500)
    c.check(elapsed_500_ms < 1000.0, "500 폴백 응답 1초 이내", f"{elapsed_500_ms:.1f}ms")
    c.check(ui_status == 200 and any("원신" in str(h.get("title", "")) for h in ui_hits),
            "Supabase 500 상태에서도 정적 검색 UI 결과 반환(무중단)",
            [h.get("title") for h in ui_hits])
    c.check(ui_ms < 1000.0, "정적 검색 응답 1초 이내", f"{ui_ms:.1f}ms")
    c.check(status_timeout == 202 and body_timeout.get("storage") == "error"
            and body_timeout.get("error_code") == "supabase_timeout",
            "Supabase 타임아웃 → 202 + error_code='supabase_timeout'", body_timeout)
    c.check(elapsed_timeout_ms < 1500.0, "타임아웃 시 상한 안에 응답(시뮬레이션 0.4s)", f"{elapsed_timeout_ms:.1f}ms")
    c.check(state["supabase_calls"] >= 2, "mock Supabase 실제 호출 흔적", f"calls={state['supabase_calls']}")
    return c.finish()


# --------------------------------------------------------------------------- #
# ③ 손상 JSON 주입 → 빌드 가드 차단(exit != 0)
# --------------------------------------------------------------------------- #
def scenario_corrupt_json_build_guard() -> dict[str, Any]:
    import build as nexa_build

    c = Checks()
    rel_valid = nexa_build.PR274_META_DATA_FILES[0]
    rel_bad = nexa_build.PR274_META_DATA_FILES[1]

    with tempfile.TemporaryDirectory(prefix="nexa-169a-corrupt-") as tmp:
        root = Path(tmp) / "root"
        dist = Path(tmp) / "dist"
        root.mkdir()
        dist.mkdir()

        # (a) 정상 JSON — 검증 후 복사 통과
        good = root / rel_valid
        good.parent.mkdir(parents=True, exist_ok=True)
        good.write_text('{"games": {"tft": {"items": []}}, "banner": {}}', encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            res_valid = nexa_build.copy_pr274_meta_data(root=root, dist=dist)
        valid_copied = (res_valid.get("copied") == [rel_valid]) and (dist / rel_valid).is_file()

        # (b) 손상 JSON(문법 오류) — die() → SystemExit(1)
        bad = root / rel_bad
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_text('{"today": [1, 2, ', encoding="utf-8")
        err = io.StringIO()
        corrupt_exit: Any = None
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            try:
                nexa_build.copy_pr274_meta_data(root=root, dist=dist)
            except SystemExit as exc:
                corrupt_exit = exc.code
        corrupt_msg = err.getvalue().strip()
        corrupt_not_copied = not (dist / rel_bad).exists()

        # (c) 최상위가 객체/배열이 아닌 JSON — 역시 die()
        bad.write_text('"단순 문자열"', encoding="utf-8")
        err = io.StringIO()
        scalar_exit: Any = None
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            try:
                nexa_build.copy_pr274_meta_data(root=root, dist=dist)
            except SystemExit as exc:
                scalar_exit = exc.code
        scalar_msg = err.getvalue().strip()

        # (d) load_json 의 JSON 문법 오류 가드
        err = io.StringIO()
        load_exit: Any = None
        bad2 = root / "data" / "broken.json"
        bad2.parent.mkdir(parents=True, exist_ok=True)
        bad2.write_text('{"broken": tru', encoding="utf-8")
        with contextlib.redirect_stderr(err):
            try:
                nexa_build.load_json(bad2, label="data/broken.json")
            except SystemExit as exc:
                load_exit = exc.code
        load_msg = err.getvalue().strip()

        # (e) 실제 프로세스 종료 코드 — 서브프로세스로도 exit != 0 확인
        bad.write_text('{"today": [1, 2, ', encoding="utf-8")
        code = (
            "import sys; "
            f"sys.path.insert(0, {str(SCRIPTS)!r}); "
            "import build; "
            f"build.copy_pr274_meta_data(root={str(root)!r}, dist={str(dist)!r})"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        subprocess_rc = proc.returncode

    c.facts.update({
        "valid_copied": valid_copied,
        "corrupt_exit_code": corrupt_exit,
        "corrupt_message": corrupt_msg[:300],
        "corrupt_not_copied_to_dist": corrupt_not_copied,
        "scalar_exit_code": scalar_exit,
        "scalar_message": scalar_msg[:300],
        "load_json_exit_code": load_exit,
        "load_json_message": load_msg[:300],
        "subprocess_exit_code": subprocess_rc,
        "subprocess_stderr_tail": (proc.stderr or "").strip()[-200:],
    })

    c.check(valid_copied, "정상 JSON 은 검증 후 dist 로 복사", rel_valid)
    c.check(corrupt_exit not in (None, 0), "손상 JSON → 빌드 가드 exit != 0 (SystemExit)",
            f"exit={corrupt_exit}")
    c.check("JSON 검증 실패" in corrupt_msg, "손상 JSON 오류 메시지에 'JSON 검증 실패'", corrupt_msg[:120])
    c.check(corrupt_not_copied, "손상 파일은 dist 로 복사되지 않음", rel_bad)
    c.check(scalar_exit not in (None, 0) and "최상위가 객체/배열이 아닙니다" in scalar_msg,
            "최상위 비객체 JSON 도 차단", f"exit={scalar_exit}")
    c.check(load_exit not in (None, 0) and "JSON 문법 오류" in load_msg,
            "load_json 도 JSON 문법 오류 시 exit != 0", f"exit={load_exit}")
    c.check(subprocess_rc != 0, "서브프로세스 실제 종료 코드 != 0", f"rc={subprocess_rc}")
    return c.finish()


# --------------------------------------------------------------------------- #
# ④ 오버레이 50KB 초과 → 빌드/검사 실패 트리거
# --------------------------------------------------------------------------- #
OVERLAY_INPUT_FILES = (
    "data/tft/meta.json",
    "site/extra/tft/index.html",
    "site/extra/lol/index.html",
    "data/game-data/silver-palace/meta.json",
    "data/game-data/silver-palace/missions.json",
    "data/game-data/silver-palace/characters.json",
    "data/game-data/silver-palace/bosses.json",
    "data/game-data/silver-palace/facts.json",
    "data/generated/meta-deltas.json",
    "data/lol/daily-honey-champs.json",
)


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"모듈을 불러올 수 없습니다: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def scenario_overlay_50kb_overflow() -> dict[str, Any]:
    c = Checks()
    with tempfile.TemporaryDirectory(prefix="nexa-169a-overlay-") as tmp:
        tmp_path = Path(tmp)
        repo = tmp_path / "repo"
        (repo / "scripts").mkdir(parents=True)
        script_copy = repo / "scripts" / "build_overlay_bundle.py"
        script_copy.write_bytes((SCRIPTS / "build_overlay_bundle.py").read_bytes())

        missing_inputs = []
        for rel in OVERLAY_INPUT_FILES:
            src = ROOT / rel
            if not src.is_file():
                missing_inputs.append(rel)
                continue
            dst = repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())

        if missing_inputs:
            c.check(False, "오버레이 입력 파일 복사", f"누락: {missing_inputs}")
            return c.finish()

        mod = _load_module(script_copy, "nexa_169a_overlay_bundle_tmp")

        # (a) 기준선 — 현재 데이터는 3게임 모두 50KB 미만
        outputs = mod.build_outputs(mod.ROOT)
        raw_sizes = {slug: int(o["raw_bytes"]) for slug, o in outputs.items()}
        gzip_sizes = {slug: int(o["gzip_bytes"]) for slug, o in outputs.items()}
        max_raw = max(raw_sizes.values())
        max_gzip = max(gzip_sizes.values())

        out_ok = tmp_path / "out_ok"
        p_build = subprocess.run(
            [sys.executable, str(script_copy), "--out-dir", str(out_ok)],
            capture_output=True, text=True)
        p_check = subprocess.run(
            [sys.executable, str(script_copy), "--out-dir", str(out_ok), "--check"],
            capture_output=True, text=True)
        written = sorted(p.name for p in out_ok.glob("*.json")) if out_ok.exists() else []

        # (b) 50KB 초과 페이로드 주입 — TFT 덱 이름에 60,000자 패딩
        meta_path = repo / "data" / "tft" / "meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        decks = meta.get("decks") or []
        if decks:
            decks[0]["name"] = str(decks[0].get("name", "")) + ("X" * 60000)
        else:
            meta["decks"] = [{"id": "overflow", "name": "X" * 60000}]
        meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")

        overflow_exc: str | None = None
        try:
            mod.build_outputs(mod.ROOT)
        except mod.BundleBuildError as exc:  # type: ignore[attr-defined]
            overflow_exc = str(exc)

        out_over = tmp_path / "out_overflow"
        p_over = subprocess.run(
            [sys.executable, str(script_copy), "--out-dir", str(out_over)],
            capture_output=True, text=True)
        over_written = sorted(p.name for p in out_over.glob("*.json")) if out_over.exists() else []

        # (c) 검사(--check)도 번들이 어긋나면 실패 — 정상 번들 1개를 1바이트 바꿔 재검사
        tampered = out_ok / "tft.json"
        tampered_rc = None
        if tampered.is_file():
            tampered.write_bytes(tampered.read_bytes() + b" ")
            p_tamper = subprocess.run(
                [sys.executable, str(script_copy), "--out-dir", str(out_ok), "--check"],
                capture_output=True, text=True)
            tampered_rc = p_tamper.returncode

    c.facts.update({
        "max_bytes_limit": OVERLAY_MAX_BYTES,
        "baseline_raw_bytes": raw_sizes,
        "baseline_gzip_bytes": gzip_sizes,
        "baseline_max_raw_bytes": max_raw,
        "baseline_max_gzip_bytes": max_gzip,
        "baseline_build_exit": p_build.returncode,
        "baseline_check_exit": p_check.returncode,
        "baseline_written": written,
        "overflow_error": overflow_exc,
        "overflow_cli_exit_code": p_over.returncode,
        "overflow_cli_stderr": (p_over.stderr or "").strip()[-300:],
        "overflow_written_files": over_written,
        "tampered_check_exit_code": tampered_rc,
    })

    c.check(all(v < OVERLAY_MAX_BYTES for v in raw_sizes.values())
            and all(v < OVERLAY_MAX_BYTES for v in gzip_sizes.values()),
            "기준선 3게임 번들 < 50KB(51,200B)", f"max raw={max_raw:,}, max gzip={max_gzip:,}")
    c.check(p_build.returncode == 0 and written == ["lol.json", "silver-palace.json", "tft.json"],
            "기준선 빌드 성공 + 3게임 파일 생성", f"rc={p_build.returncode}, files={written}")
    c.check(p_check.returncode == 0 and "up to date" in (p_check.stdout or ""),
            "기준선 --check 통과", f"rc={p_check.returncode}")
    c.check(overflow_exc is not None and "한도 51,200" in overflow_exc,
            "50KB 초과 → BundleBuildError(한도 51,200)", (overflow_exc or "예외 없음")[:160])
    c.check(p_over.returncode != 0, "50KB 초과 CLI exit != 0", f"rc={p_over.returncode}")
    c.check("한도 51,200" in (p_over.stderr or ""),
            "CLI 실패 메시지에 한도 51,200 명시", (p_over.stderr or "").strip()[-120:])
    c.check(over_written == [], "50KB 초과 시 번들 파일을 쓰지 않음", over_written)
    c.check(tampered_rc == 1, "--check 는 번들 불일치 시 exit 1", f"rc={tampered_rc}")
    return c.finish()


# --------------------------------------------------------------------------- #
# 실행기
# --------------------------------------------------------------------------- #
SCENARIOS: tuple[tuple[str, str, Callable[[], dict[str, Any]]], ...] = (
    ("sheets_503_timeout",
     "Google Sheets 503/타임아웃 → Stale 캐시 폴백",
     scenario_sheets_503_timeout),
    ("supabase_500_search_fallback",
     "Supabase 500/타임아웃 → 검색 UI 무중단 폴백 계약",
     scenario_supabase_500_search_fallback),
    ("corrupt_json_build_guard",
     "손상 JSON 주입 → 빌드 가드 차단(exit != 0)",
     scenario_corrupt_json_build_guard),
    ("overlay_50kb_overflow",
     "오버레이 50KB 초과 → 빌드/검사 실패 트리거",
     scenario_overlay_50kb_overflow),
)
SCENARIO_IDS = tuple(sid for sid, _, _ in SCENARIOS)


def run_scenarios(only: list[str] | None = None) -> dict[str, Any]:
    """시나리오들을 실행해 결과 dict 를 돌려준다(예외는 FAIL 로 기록)."""
    selected = [s for s in SCENARIOS if not only or s[0] in only]
    results: list[dict[str, Any]] = []
    for idx, (sid, title, fn) in enumerate(selected, start=1):
        t0 = time.perf_counter()
        checks: list[dict] = []
        facts: dict[str, Any] = {}
        error: str | None = None
        try:
            payload = fn()
            checks = payload.get("checks", [])
            facts = payload.get("facts", {})
            status = "PASS"
        except ScenarioFailure as exc:
            checks = exc.checks
            facts = exc.facts
            status = "FAIL"
            error = str(exc)
        except Exception as exc:  # noqa: BLE001 — 어떤 예외든 FAIL 로 보고하고 계속
            status = "FAIL"
            error = f"{type(exc).__name__}: {exc}"
        results.append({
            "order": idx,
            "id": sid,
            "title": title,
            "status": status,
            "error": error,
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "checks_total": len(checks),
            "checks_failed": sum(1 for ch in checks if not ch.get("ok")),
            "checks": checks,
            "facts": facts,
        })
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = len(results) - passed
    return {
        "ok": failed == 0 and len(results) > 0,
        "suite": "169-A",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "scenarios": results,
    }


def format_report(report: dict[str, Any]) -> str:
    lines = [f"[169-A 장애 복구 검증] {report['passed']}/{report['total']} PASS"
             + ("" if report["failed"] == 0 else f" · {report['failed']} FAIL")]
    for r in report["scenarios"]:
        mark = "PASS" if r["status"] == "PASS" else "FAIL"
        lines.append(f"  [{r['order']}/{report['total']}] {mark} {r['id']} — {r['title']} "
                     f"({r['duration_ms']:.0f}ms · 체크 {r['checks_total'] - r['checks_failed']}/{r['checks_total']})")
        if r["status"] != "PASS":
            lines.append(f"         ↳ {r['error']}")
    lines.append("  종료 코드 0 = 전부 PASS" if report["ok"] else "  종료 코드 1 = 하나 이상 FAIL")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="169-A 장애 시나리오별 자동 복구 검증기")
    parser.add_argument("--json", action="store_true", help="JSON 리포트로 출력")
    parser.add_argument("--only", action="append", default=None, metavar="ID",
                        help="지정한 시나리오 ID 만 실행(여러 번 지정 가능)")
    parser.add_argument("--list", action="store_true", help="시나리오 ID 목록만 출력")
    args = parser.parse_args(argv)

    if args.list:
        for sid, title, _ in SCENARIOS:
            print(f"{sid}\t{title}")
        return 0
    if args.only:
        unknown = [x for x in args.only if x not in SCENARIO_IDS]
        if unknown:
            print(f"[169-A] 알 수 없는 시나리오 ID: {unknown} (가능: {list(SCENARIO_IDS)})", file=sys.stderr)
            return 2

    report = run_scenarios(only=args.only)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
