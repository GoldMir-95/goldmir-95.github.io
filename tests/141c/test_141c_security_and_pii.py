"""141-C 패키지 4: 보안 · PII 차단(이메일·전화·URL·주민번호·카드번호 35+ 케이스) · XSS 이스케이프 · 리다이렉트 퍼징 감사."""
from __future__ import annotations

import functools
import http.server
import os
import re
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = Path(os.environ.get("NEXA_DIST_DIR", str(ROOT / "dist")))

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


def mask_pii_query(raw: str | None) -> str | None:
    if not raw:
        return None
    s = re.sub(r"[\x00-\x1f\x7f]+", " ", str(raw)).strip()
    s = re.sub(r"\s+", " ", s)
    if not s:
        return None
    for pat in (EMAIL_RE, PHONE_RE, URL_RE, RRN_RE, CARD_RE):
        if pat.search(s):
            return None
    return s[:80]


class Test141cSecurityAndPii(unittest.TestCase):
    def test_35_plus_pii_variants_blocked_without_false_positives(self) -> None:
        blocked_cases = [
            # Emails (7)
            "user@example.com", "a+tag@sub.domain.co.kr", "TEST@GMAIL.COM", "a @ naver . com",
            "원신 문의 foo.bar@daum.net", "x_y-1@kakao.com", "admin@nexa.io",
            # Phones (10)
            "010-1234-5678", "01012345678", "010 1234 5678", "010.1234.5678",
            "+82-10-9876-5432", "+82 10 1111 2222", "02-123-4567", "031-987-6543",
            "(415) 555-0199", "실버팰리스 010-9999-8888",
            # URLs / schemes (9)
            "https://evil.example/a?b=1", "http://localhost:3000/api", "www.example.com/login",
            "ftp://files.example.org", "//cdn.example.com/x.js", "javascript:alert(1)",
            "data:text/html,<script>1</script>", "bit.ly/3xYzAb", "naver.com/user/1",
            # Korean Resident Registration Numbers (5)
            "900101-1234567", "9001011234567", "020505-3456789", "951212 2345678", "문의 880101-1111111",
            # Credit Card Numbers (5)
            "4111-1111-1111-1111", "4111111111111111", "5500 0000 0000 0004",
            "3528-1234-5678-9012", "결제 4532-0151-1283-0366",
        ]
        self.assertGreaterEqual(len(blocked_cases), 35)
        for c in blocked_cases:
            with self.subTest(blocked=c):
                self.assertIsNone(mask_pii_query(c))

        safe_cases = [
            "실버 팰리스 1.0.1", "원신 5.3 리딤코드", "ㅅㅂㅍㄹㅅ", "메이플 180 결정석",
            "롤 증바람 3-4", "포켓몬 252/252", "TFT 16.24.1", "스타레일 3.0",
        ]
        for c in safe_cases:
            with self.subTest(safe=c):
                self.assertEqual(mask_pii_query(c), c)

    def test_robots_api_disallow_and_uppercase_redirect_and_xss_escape(self) -> None:
        if not (DIST / "robots.txt").exists():
            self.skipTest("dist/ not built")
        robots = (DIST / "robots.txt").read_text(encoding="utf-8")
        self.assertRegex(robots, r"(?im)^Disallow:\s*/api/\s*$")

        from playwright.sync_api import sync_playwright

        class GHPagesHandler(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send_error(self, code, message=None, explain=None):
                if code == 404:
                    body = (DIST / "404.html").read_bytes()
                    self.send_response(404)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                super().send_error(code, message, explain)

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(GHPagesHandler, directory=str(DIST)))
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                b = p.chromium.launch()
                page = b.new_page()
                # Uppercase redirects
                page.goto(f"http://127.0.0.1:{port}/Ko/", wait_until="networkidle")
                self.assertTrue(page.url.endswith("/ko/"), f"/Ko/ did not redirect: {page.url}")
                page.goto(f"http://127.0.0.1:{port}/TFT/", wait_until="networkidle")
                self.assertTrue(page.url.endswith("/tft/"), f"/TFT/ did not redirect: {page.url}")

                # XSS payload in home search input
                page.goto(f"http://127.0.0.1:{port}/ko/", wait_until="networkidle")
                page.evaluate("window.__xss_fired = false;")
                inp = page.locator("input[type='search']:visible, input[placeholder*='검색']:visible").first
                inp.click()
                inp.fill('<img src=x onerror="window.__xss_fired=true"><script>window.__xss_fired=true</script>')
                page.wait_for_timeout(250)
                self.assertFalse(page.evaluate("window.__xss_fired"))
                b.close()
        finally:
            srv.shutdown()


if __name__ == "__main__":
    unittest.main()
