"""160-A — `docs/160a-day1-ops-kit/day1_launch_verify.py` 회귀 테스트 (로컬 HTTP 목 서버).

    python3 -m pytest tests/160a/test_160a_launch_verify.py -q

검증 범위
---------
1) 정상 사이트 — 7경로 200 · 메타태그 · JSON-LD · PII(공개 제보 이메일 제외) 통과 → exit 0 · 기본 예산 10초 이내.
2) 오류 — 한 경로 404 → exit 1 · 실패 경로/사유 보고.
3) PII 노출 — 전화번호·이메일·JWT/비밀키가 있으면 exit 1 · pii_hits(마스킹) 기록.
4) 메타 누락·JSON-LD 깨짐 → exit 1.
5) --timeout 예산 초과(느린 응답) → exit 1 · 예산 안에 종료.
6) 사용법 오류(잘못된 URL·timeout<=0) → exit 2.
"""
from __future__ import annotations

import contextlib
import http.server
import importlib.util
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "docs" / "160a-day1-ops-kit" / "day1_launch_verify.py"

HTML_PATHS = ("/ko/", "/silver-palace/", "/tft/", "/lol/")


def load_mod():
    spec = importlib.util.spec_from_file_location("day1_launch_verify_160a", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


VALID_ROBOTS = """User-agent: *
Allow: /
Disallow: /api/

Sitemap: https://goldmir-95.github.io/sitemap.xml
"""

VALID_SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://goldmir-95.github.io/ko/</loc></url>
  <url><loc>https://goldmir-95.github.io/tft/</loc></url>
</urlset>
"""

VALID_HEALTH = {
    "ok": True,
    "status": "ok",
    "mode": "production_ready",
    "version": "149-a",
    "time": "2026-12-27T00:00:00.000Z",
    "env": {"present": ["NEXT_PUBLIC_SUPABASE_URL"], "missing": ["SUPABASE_SERVICE_ROLE_KEY"]},
    "sheets": {"missions": {"configured": True}},
    "supabase": {"configured": False, "missing": ["SUPABASE_SERVICE_ROLE_KEY"]},
    "analytics": {"storage_ready": False, "search_events_table": "search_events",
                  "page_views_table": "page_views"},
    "site": {"url_configured": True, "origin": "https://goldmir-95.github.io"},
}


def html_page(path: str, extra_body: str = "", description: str = "테스트 설명",
              jsonld: str | None = None, lang: str = "ko") -> str:
    canonical = f"https://goldmir-95.github.io{path}"
    if jsonld is None:
        jsonld = json.dumps({"@context": "https://schema.org",
                             "@graph": [{"@type": "WebPage", "name": "NEXA"}]}, ensure_ascii=False)
    desc_tag = f'<meta name="description" content="{description}">' if description is not None else ""
    return (
        f'<!doctype html><html lang="{lang}"><head>'
        f"<title>NEXA 테스트 페이지</title>"
        f"{desc_tag}"
        f'<link rel="canonical" href="{canonical}">'
        f'<meta property="og:url" content="{canonical}">'
        f'<meta property="og:title" content="NEXA 테스트 페이지">'
        f'<meta property="og:image" content="https://goldmir-95.github.io/og.png">'
        f'<script type="application/ld+json">{jsonld}</script>'
        f"</head><body><h1>NEXA</h1>{extra_body}</body></html>"
    )


def valid_routes() -> dict[str, tuple[int, str, str]]:
    routes = {
        "/robots.txt": (200, "text/plain; charset=utf-8", VALID_ROBOTS),
        "/sitemap.xml": (200, "application/xml; charset=utf-8", VALID_SITEMAP),
        "/api/health": (200, "application/json", json.dumps(VALID_HEALTH)),
    }
    for p in HTML_PATHS:
        # 공개 제보 연락처(goldmir100@gmail.com)는 허용 — 실제 사이트 페이지에 들어 있는 주소
        extra = "제보는 goldmir100@gmail.com" if p == "/silver-palace/" else ""
        routes[p] = (200, "text/html; charset=utf-8", html_page(p, extra_body=extra))
    return routes


class MockSite:
    def __init__(self):
        self.routes = valid_routes()
        self.delay: dict[str, float] = {}

    def serve(self):
        state = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_GET(self):
                path = self.path.split("?", 1)[0]
                d = state.delay.get(path, 0)
                if d:
                    time.sleep(d)
                status, ctype, body = state.routes.get(path, (404, "text/plain; charset=utf-8", "not found"))
                data = body.encode("utf-8") if isinstance(body, str) else body
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        srv.daemon_threads = True
        return srv


@contextlib.contextmanager
def serve(mutate=None, delay=None):
    site = MockSite()
    if mutate:
        mutate(site.routes)
    if delay:
        site.delay.update(delay)
    srv = site.serve()
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()
        srv.server_close()


def run_cli(*args: str, timeout: float = 30.0) -> tuple[int, str, str]:
    proc = subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def run_json(url: str, *extra: str) -> tuple[int, dict]:
    rc, out, err = run_cli("--url", url, "--json", *extra)
    assert out.strip(), err
    return rc, json.loads(out.strip())


def check_by_path(report: dict, path: str) -> dict:
    return next(c for c in report["checks"] if c["path"] == path)


class TestNormalSite:
    def test_all_seven_paths_pass_within_default_10s_budget(self):
        with serve() as url:
            rc, report = run_json(url)
        assert rc == 0, report
        assert report["ok"] is True
        assert report["summary"] == {"total": 7, "passed": 7, "failed": 0}
        assert report["timeout_sec"] == 10.0
        assert report["elapsed_ms"] < 10_000
        assert [c["path"] for c in report["checks"]] == [
            "/robots.txt", "/sitemap.xml", "/api/health", "/ko/", "/silver-palace/", "/tft/", "/lol/"]
        assert all(c["ok"] and c["status"] == 200 for c in report["checks"])
        # 공개 제보 이메일(goldmir100@gmail.com)이 있어도 PII 실패가 아니다
        assert check_by_path(report, "/silver-palace/")["pii_hits"] == []

    def test_text_output_pass(self):
        with serve() as url:
            rc, out, err = run_cli("--url", url)
        assert rc == 0, err
        assert "PASS (7/7)" in out
        assert "/tft/ 200" in out

    def test_custom_timeout_option_accepted(self):
        with serve() as url:
            rc, report = run_json(url, "--timeout", "3")
        assert rc == 0
        assert report["timeout_sec"] == 3.0


class TestFailures:
    def test_404_fails_and_reports_path(self):
        def mutate(routes):
            routes.pop("/tft/", None)
        with serve(mutate) as url:
            rc, report = run_json(url)
        assert rc == 1
        assert report["ok"] is False
        assert report["summary"]["failed"] == 1
        tft = check_by_path(report, "/tft/")
        assert tft["ok"] is False and tft["status"] == 404
        assert any("404" in e for e in tft["errors"])
        assert check_by_path(report, "/ko/")["ok"] is True

    def test_pii_phone_in_page_fails_with_masked_hit(self):
        def mutate(routes):
            routes["/lol/"] = (200, "text/html; charset=utf-8",
                               html_page("/lol/", extra_body="<p>문의 010-1234-5678</p>"))
        with serve(mutate) as url:
            rc, report = run_json(url)
        assert rc == 1
        lol = check_by_path(report, "/lol/")
        assert lol["ok"] is False
        assert any(h["kind"] == "phone_kr" for h in lol["pii_hits"])
        assert any("PII" in e for e in lol["errors"])
        # 리포트에 원문을 다시 싣지 않는다(마스킹)
        dumped = json.dumps(report, ensure_ascii=False)
        assert "010-1234-5678" not in dumped

    def test_pii_email_in_page_fails(self):
        def mutate(routes):
            routes["/ko/"] = (200, "text/html; charset=utf-8",
                              html_page("/ko/", extra_body="<p>연락 leo.shek@example.com</p>"))
        with serve(mutate) as url:
            rc, report = run_json(url)
        assert rc == 1
        ko = check_by_path(report, "/ko/")
        assert any(h["kind"] == "email" for h in ko["pii_hits"])

    def test_secret_in_health_fails(self):
        def mutate(routes):
            leaked = dict(VALID_HEALTH, leak="sb_secret_abcdefghijklmnop1234567890")
            routes["/api/health"] = (200, "application/json", json.dumps(leaked))
        with serve(mutate) as url:
            rc, report = run_json(url)
        assert rc == 1
        health = check_by_path(report, "/api/health")
        assert health["ok"] is False
        assert any(h["kind"] == "secret" for h in health["pii_hits"])

    def test_health_bad_json_fails(self):
        def mutate(routes):
            routes["/api/health"] = (200, "application/json", "{not json")
        with serve(mutate) as url:
            rc, report = run_json(url)
        assert rc == 1
        assert any("JSON" in e for e in check_by_path(report, "/api/health")["errors"])

    def test_missing_meta_and_broken_jsonld_fail(self):
        def mutate(routes):
            routes["/ko/"] = (200, "text/html; charset=utf-8",
                              html_page("/ko/", description=None, jsonld="{broken json"))
        with serve(mutate) as url:
            rc, report = run_json(url)
        assert rc == 1
        errs = check_by_path(report, "/ko/")["errors"]
        assert any("description" in e for e in errs)
        assert any("JSON-LD" in e for e in errs)

    def test_robots_full_block_fails(self):
        def mutate(routes):
            routes["/robots.txt"] = (200, "text/plain; charset=utf-8",
                                     "User-agent: *\nDisallow: /\nSitemap: https://goldmir-95.github.io/sitemap.xml\n")
        with serve(mutate) as url:
            rc, report = run_json(url)
        assert rc == 1
        assert any("Disallow" in e for e in check_by_path(report, "/robots.txt")["errors"])

    def test_slow_response_hits_timeout_budget(self):
        with serve(delay={"/tft/": 2.0}) as url:
            t0 = time.monotonic()
            rc, report = run_json(url, "--timeout", "0.5")
            wall = time.monotonic() - t0
        assert rc == 1
        tft = check_by_path(report, "/tft/")
        assert tft["ok"] is False and tft["status"] is None
        assert tft["errors"], "타임아웃 사유가 기록돼야 합니다"
        assert report["elapsed_ms"] < 2500
        assert wall < 4.0  # 예산 0.5초 + 프로세스 기동 오버헤드
        assert check_by_path(report, "/ko/")["ok"] is True

    def test_bad_usage_returns_2(self):
        rc, _out, err = run_cli("--url", "ftp://example.com")
        assert rc == 2 and "ERROR" in err
        rc2, _out2, err2 = run_cli("--url", "http://127.0.0.1:1", "--timeout", "0")
        assert rc2 == 2 and "ERROR" in err2


class TestUnit:
    def test_scan_pii_allowlist_and_kinds(self):
        mod = load_mod()
        assert mod.scan_pii("제보는 goldmir100@gmail.com 으로") == []
        kinds = {h["kind"] for h in mod.scan_pii(
            "a@b.co 010-1234-5678 02-123-4567 900101-1234567 1234-5678-9012-3456 "
            "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijklmnop sb_secret_abcdefghij123456")}
        assert {"email", "phone_kr", "phone_tel", "rrn", "card", "jwt", "secret"} <= kinds

    def test_normalize_base(self):
        mod = load_mod()
        assert mod._normalize_base("https://goldmir-95.github.io/") == "https://goldmir-95.github.io"
        assert mod._normalize_base("https://example.com/sub/") == "https://example.com/sub"
        assert mod._normalize_base("ftp://x") is None
        assert mod._normalize_base("not a url") is None

    def test_default_timeout_is_10_seconds(self):
        mod = load_mod()
        args = mod.build_parser().parse_args(["--url", "https://example.com"])
        assert args.timeout == 10.0
        assert args.json is False
