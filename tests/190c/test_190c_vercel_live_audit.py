#!/usr/bin/env python3
"""190-C: Vercel 배포 엔드포인트 계약 · 보안 헤더 · PII 차단 · PR #337 기준선 회귀 게이트."""

from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import unittest
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
NEXT_ROOT = ROOT / "nextjs-app"

VERCEL_BASE_URL = os.environ.get("NEXA_VERCEL_URL", "https://goldmir-95-github-io.vercel.app").rstrip("/")

REQUIRED_ENDPOINTS = (
    "src/app/api/health/route.ts",
    "src/app/api/search/unified/route.ts",
    "src/app/api/events/search/route.ts",
    "src/app/sitemap.ts",
    "src/app/robots.ts",
)

FORBIDDEN_VISIBLE_DEV_LABELS = (
    re.compile(r"\b164-B\b"),
    re.compile(r"\bSSOT\b"),
    re.compile(r"검증\s*PENDING"),
    re.compile(r"내부\s*KPI\s*200명"),
)


class Test190CVercelLiveAudit(unittest.TestCase):
    """기본 오프라인 계약 검사 + NEXA_RUN_VERCEL_LIVE=1 지정 시 실서버 Vercel 스모크."""

    def test_vercel_api_routes_and_security_headers_contract(self) -> None:
        next_cfg = (NEXT_ROOT / "next.config.ts").read_text(encoding="utf-8")
        for header in (
            "X-Content-Type-Options",
            "Referrer-Policy",
            "X-Frame-Options",
            "Cache-Control",
            "no-store",
            "/api/:path*",
        ):
            self.assertIn(header, next_cfg, f"Missing '{header}' in nextjs-app/next.config.ts")

        for rel in REQUIRED_ENDPOINTS:
            self.assertTrue((NEXT_ROOT / rel).exists(), f"Missing Vercel route: nextjs-app/{rel}")

        unified = (NEXT_ROOT / "src/app/api/search/unified/route.ts").read_text(encoding="utf-8")
        self.assertIn("429", unified)
        self.assertIn("Retry-After", unified)

        ev_search = (NEXT_ROOT / "src/app/api/events/search/route.ts").read_text(encoding="utf-8")
        self.assertIn("containsPii", ev_search)
        self.assertIn("sanitizeQuery", ev_search)
        self.assertIn("400", ev_search)

        sitemap = (NEXT_ROOT / "src/app/sitemap.ts").read_text(encoding="utf-8")
        self.assertIn("published", sitemap)
        self.assertIn("getPublishedMissions", sitemap)

        robots = (NEXT_ROOT / "src/app/robots.ts").read_text(encoding="utf-8")
        self.assertIn("/sitemap.xml", robots)

    def test_pr337_baseline_targets_and_source_integrity(self) -> None:
        cfg = (ROOT / "config.json").read_text(encoding="utf-8")
        self.assertIn("https://goldmir-95.github.io", cfg)
        for rel in (
            "site/extra/silver-palace/index.html",
            "site/extra/lol/index.html",
            "site/extra/arc-raiders/index.html",
        ):
            path = ROOT / rel
            self.assertTrue(path.exists(), f"Missing hub HTML: {rel}")

        for html_file in sorted((ROOT / "site/extra").glob("*/index.html")):
            raw = html_file.read_text(encoding="utf-8")
            visible = re.sub(r"<!--.*?-->", "", raw, flags=re.DOTALL)
            visible = re.sub(r"<script\b[^>]*>.*?</script>", "", visible, flags=re.DOTALL | re.IGNORECASE)
            visible = re.sub(r"<style\b[^>]*>.*?</style>", "", visible, flags=re.DOTALL | re.IGNORECASE)
            for pat in FORBIDDEN_VISIBLE_DEV_LABELS:
                self.assertIsNone(
                    pat.search(visible),
                    f"Forbidden internal label {pat.pattern} found in visible DOM of {html_file}",
                )

    @unittest.skipUnless(
        os.environ.get("NEXA_RUN_VERCEL_LIVE") == "1",
        "Set NEXA_RUN_VERCEL_LIVE=1 on a network-enabled host to audit live Vercel endpoints",
    )
    def test_live_vercel_endpoints(self) -> None:
        # 1. /api/health
        with urllib.request.urlopen(f"{VERCEL_BASE_URL}/api/health", timeout=15) as resp:
            self.assertEqual(resp.status, 200)
            health = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(health.get("ok"))
            self.assertIn("supabase", health)
            self.assertIn("sheets", health)

        # 2. /api/search/unified?q=ㅅㄱㅌ
        with urllib.request.urlopen(
            f"{VERCEL_BASE_URL}/api/search/unified?q=%E3%85%85%E3%84%B1%E3%85%8C", timeout=15
        ) as resp:
            self.assertEqual(resp.status, 200)
            payload = json.loads(resp.read().decode("utf-8"))
            self.assertIsInstance(payload, dict)

        # 3. POST /api/events/search PII probes + security headers
        for pii_query in ("test@example.com", "010-1234-5678", "https://evil.com"):
            data = json.dumps({"query": pii_query, "results": 0}).encode("utf-8")
            req = urllib.request.Request(
                f"{VERCEL_BASE_URL}/api/events/search",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    status = resp.status
                    headers = {k.lower(): v for k, v in resp.headers.items()}
                    body = resp.read().decode("utf-8", errors="ignore")
            except urllib.error.HTTPError as err:
                status = err.code
                headers = {k.lower(): v for k, v in err.headers.items()}
                body = err.read().decode("utf-8", errors="ignore")
            self.assertIn(status, (200, 202, 400, 422), f"Unexpected status {status} for PII query {pii_query}: {body[:120]}")
            if status == 202:
                parsed = json.loads(body)
                self.assertTrue(parsed.get("pii_blocked"), f"Expected pii_blocked=true for {pii_query}: {parsed}")
                self.assertFalse(parsed.get("stored"), f"Expected stored=false for {pii_query}: {parsed}")
                self.assertIsNone(parsed.get("zero_result_query"), f"Expected zero_result_query=null for {pii_query}: {parsed}")
            self.assertNotIn(pii_query, body, f"Raw PII echoed in response body for {pii_query}")
            self.assertEqual(headers.get("x-content-type-options", "").lower(), "nosniff")
            self.assertIn("referrer-policy", headers)
            self.assertIn("x-frame-options", headers)

        # 4. /sitemap.xml & /robots.txt
        for seo_path, must_contain in (("/sitemap.xml", "<loc>"), ("/robots.txt", "Sitemap:")):
            res = subprocess.run(
                ["curl", "-sS", "--max-time", "15", f"{VERCEL_BASE_URL}{seo_path}"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"curl failed for {seo_path}")
            self.assertIn(must_contain, res.stdout)


if __name__ == "__main__":
    unittest.main()
