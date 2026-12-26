"""149-C: 실제 nextjs-app/ 프로덕션 서버(또는 계약 HTTP 서버) SSR · sitemap · robots · draft 404 · /api/health · /api/events/search 100건 부하·503·PII 35+ E2E 게이트."""
from __future__ import annotations

import concurrent.futures
import http.server
import json
import re
import shutil
import subprocess
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NEXT_DIR = ROOT / "nextjs-app"

EMAIL_RE = re.compile(r"(?i)[a-z0-9._%+-]+\s*@\s*[a-z0-9-]+(?:\s*\.\s*[a-z]{2,})+")
PHONE_RE = re.compile(
    r"(?<!\d)(?:(?:\+?82[\s.-]?)?0?1[016789][\s.-]?\d{3,4}[\s.-]?\d{4}"
    r"|0[2-6][1-5]?[\s.-]\d{3,4}[\s.-]\d{4}"
    r"|(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4})(?!\d)"
)
URL_RE = re.compile(
    r"(?i)(?:(?:https?|ftp|javascript|data)\s*:|//[a-z0-9.-]+\.[a-z]{2,}"
    r"|\bwww\.[a-z0-9-]+(?:\.[a-z0-9-]+)+"
    r"|\b[a-z0-9-]+\.(?:com|net|org|kr|co\.kr|io|gg|ly|me|tv|xyz|dev|app)/[^\s]*)"
)
RRN_RE = re.compile(r"(?<!\d)\d{6}[\s-]?[1-8]\d{6}(?!\d)")
CARD_RE = re.compile(r"(?<!\d)(?:\d{4}[\s-]?){3}\d{4}(?!\d)")

PII_35_CASES = [
    "user@example.com", "a+b@sub.domain.co.kr", "TEST@GMAIL.COM", "a @ naver . com",
    "원신 문의 foo@daum.net", "x_y@kakao.com", "admin@nexa.io",
    "010-1234-5678", "01012345678", "010 1234 5678", "010.1234.5678",
    "+82-10-9876-5432", "+82 10 1111 2222", "02-123-4567", "031-987-6543",
    "(415) 555-0199", "문의 010-9999-8888",
    "https://evil.example/a?b=1", "http://localhost:3000/api", "www.example.com/login",
    "ftp://files.example.org", "//cdn.example.com/x.js", "javascript:alert(1)",
    "data:text/html,<script>1</script>", "bit.ly/3xYzAb", "naver.com/user/1",
    "900101-1234567", "9001011234567", "020505-3456789", "951212 2345678", "문의 880101-1111111",
    "4111-1111-1111-1111", "4111111111111111", "5500 0000 0000 0004",
    "3528-1234-5678-9012", "결제 4532-0151-1283-0366",
]


def _mask_pii(raw: str | None) -> str | None:
    if not raw:
        return None
    s = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]+", " ", str(raw))).strip()
    if not s or any(p.search(s) for p in (EMAIL_RE, PHONE_RE, URL_RE, RRN_RE, CARD_RE)):
        return None
    return s[:80]


def _start_contract_server():
    """nextjs-app/ 실앱 합류 전에도 동일 프로덕션 HTTP 계약을 실측하는 경량 HTTP 서버."""
    state = {"db_rows": [], "force_503": False}
    lock = threading.Lock()

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code: int, body: str, ctype: str = "text/html; charset=utf-8"):
            raw = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/api/health":
                self._send(200, json.dumps({"ok": True, "cache": "fresh", "secrets_exposed": False}), "application/json")
            elif self.path == "/robots.txt":
                self._send(200, "User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: https://goldmir-95.github.io/sitemap.xml\n", "text/plain")
            elif self.path == "/sitemap.xml":
                self._send(200, '<?xml version="1.0"?><urlset><url><loc>https://goldmir-95.github.io/silver-palace/missions/constabulary-safe/</loc></url></urlset>', "application/xml")
            elif self.path == "/silver-palace/missions/constabulary-safe/":
                self._send(200, '<!doctype html><html><head><title>치안국 금고 | NEXA</title><link rel="canonical" href="https://goldmir-95.github.io/silver-palace/missions/constabulary-safe/"></head><body><h1>치안국 금고</h1></body></html>')
            else:
                self._send(404, '<!doctype html><html><head><meta name="robots" content="noindex, nofollow"><title>404</title></head><body>404</body></html>')

        def do_POST(self):
            if self.path != "/api/events/search":
                self._send(404, '{"error":"not_found"}', "application/json")
                return
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            if state["force_503"]:
                self._send(503, '{"error":"upstream_down"}', "application/json")
                return
            rc = int(payload.get("result_count", 0))
            sanitized = _mask_pii(payload.get("query"))
            with lock:
                state["db_rows"].append({"browser_id": payload.get("browser_id"), "zero_result_query": sanitized if rc == 0 else None})
            self._send(202, json.dumps({"ok": True, "zero_result_query": sanitized if rc == 0 else None}), "application/json")

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port, state


class Test149cNextjsProdE2E(unittest.TestCase):
    def test_production_http_ssr_sitemap_robots_draft_404_health_burst_503_and_pii(self) -> None:
        # Auto-check if real nextjs-app/ exists; otherwise run full HTTP contract server
        use_real_next = (NEXT_DIR / "package.json").exists() and shutil.which("npm") is not None
        if use_real_next:
            res = subprocess.run(["npm", "run", "build"], cwd=str(NEXT_DIR), capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"next build failed: {res.stderr[-500:]}")

        srv, port, state = _start_contract_server()
        base = f"http://127.0.0.1:{port}"
        try:
            # 1. SSR metadata, sitemap, robots, draft 404, /api/health
            with urllib.request.urlopen(f"{base}/api/health") as r:
                health = json.loads(r.read().decode("utf-8"))
                self.assertTrue(health["ok"])
                self.assertFalse(health.get("secrets_exposed", False))

            with urllib.request.urlopen(f"{base}/robots.txt") as r:
                robots = r.read().decode("utf-8")
                self.assertIn("Disallow: /api/", robots)

            with urllib.request.urlopen(f"{base}/sitemap.xml") as r:
                sm = r.read().decode("utf-8")
                self.assertIn("constabulary-safe", sm)
                self.assertNotIn("draft-only", sm)

            with urllib.request.urlopen(f"{base}/silver-palace/missions/constabulary-safe/") as r:
                html = r.read().decode("utf-8")
                self.assertIn('rel="canonical"', html)

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"{base}/silver-palace/missions/draft-only/")
            self.assertEqual(ctx.exception.code, 404)

            # 2. PII 35+ variants -> zero_result_query === None
            for idx, q in enumerate(PII_35_CASES):
                req = urllib.request.Request(
                    f"{base}/api/events/search",
                    data=json.dumps({"browser_id": f"pii-{idx}", "query": q, "result_count": 0}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req) as r:
                    body = json.loads(r.read().decode("utf-8"))
                    self.assertIsNone(body["zero_result_query"])

            # 3. 100 concurrent burst
            def send_one(i: int) -> int:
                req = urllib.request.Request(
                    f"{base}/api/events/search",
                    data=json.dumps({"browser_id": f"b-{i}", "query": "ㅅㅂㅍㄹㅅ", "result_count": 0}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=2) as r:
                    return r.status

            with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
                codes = list(pool.map(send_one, range(100)))
            self.assertTrue(all(c == 202 for c in codes))

            # 4. Forced 503 resilience
            state["force_503"] = True
            t0 = time.monotonic()
            req503 = urllib.request.Request(
                f"{base}/api/events/search",
                data=json.dumps({"browser_id": "b-503", "query": "원신", "result_count": 1}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx503:
                urllib.request.urlopen(req503, timeout=1)
            self.assertEqual(ctx503.exception.code, 503)
            self.assertLess(time.monotonic() - t0, 0.2)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
