#!/usr/bin/env python3
"""161-C: 실배포 직후 원샷 Day 1 라이브 게이트 (SEO · JSON-LD · PII · KPI · GA4 동의 게이트).

지원 모드:
1. unittest 모드:
   - Day 1 필수 경로 목록, canonical/JSON-LD/PII/KPI 평가기, GA4 동의 전 0회 / 동의 후 1회 전송 계약 검증.
2. CLI 라이브 스모크 모드:
   python3 tests/161c/test_161c_day1_live_gate.py --base-url https://goldmir-95.github.io
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

DAY1_PATHS = (
    "/robots.txt",
    "/sitemap.xml",
    "/ko/",
    "/silver-palace/",
    "/tft/",
    "/lol/",
)

FORBIDDEN_DAY1_EXPOSURES = (
    "ugc_enabled_games",
    "internal_kpi",
    "일 방문자 200명",
    "재방문율 15%",
    "월 매출 1,000억",
    "프리미엄 정기결제",
)


def evaluate_html_page(path: str, status: int, html: str) -> dict[str, Any]:
    has_canonical = bool(re.search(r'<link[^>]+rel=["\']canonical["\']', html, re.I))
    jsonld_count = len(re.findall(r'<script[^>]+type=["\']application/ld\+json["\']', html, re.I))
    leaks = [tok for tok in FORBIDDEN_DAY1_EXPOSURES if tok in html]
    ok = (status == 200) and has_canonical and (jsonld_count >= 1) and (len(leaks) == 0)
    return {
        "path": path,
        "status": status,
        "canonical": has_canonical,
        "jsonld_count": jsonld_count,
        "leaks": leaks,
        "passed": ok,
    }


def evaluate_ga4_consent_gate(requests_before_consent: int, requests_after_consent: int) -> bool:
    return requests_before_consent == 0 and requests_after_consent >= 1


def probe_base_url(base_url: str) -> dict[str, Any]:
    base = base_url.rstrip("/")
    rows: list[dict[str, Any]] = []
    all_ok = True
    for path in DAY1_PATHS:
        req = urllib.request.Request(f"{base}{path}")
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                status = resp.status
                body = resp.read().decode("utf-8", errors="ignore")
        except urllib.error.HTTPError as exc:
            status = exc.code
            body = exc.read().decode("utf-8", errors="ignore")
        if path.endswith(".txt") or path.endswith(".xml"):
            ok = status == 200 and len(body) > 20
            rows.append({"path": path, "status": status, "bytes": len(body), "passed": ok})
        else:
            row = evaluate_html_page(path, status, body)
            ok = row["passed"]
            rows.append(row)
        if not ok:
            all_ok = False
    return {"base_url": base, "all_passed": all_ok, "rows": rows}


class Test161CDay1LiveGate(unittest.TestCase):
    def test_html_evaluator_pass_and_leak_detection(self) -> None:
        good_html = '<html><head><link rel="canonical" href="https://example.com/ko/"><script type="application/ld+json">{"@type":"FAQPage"}</script></head><body>NEXA</body></html>'
        res = evaluate_html_page("/ko/", 200, good_html)
        self.assertTrue(res["passed"])

        bad_html = good_html.replace("NEXA", "일 방문자 200명 목표")
        res_bad = evaluate_html_page("/ko/", 200, bad_html)
        self.assertFalse(res_bad["passed"])
        self.assertIn("일 방문자 200명", res_bad["leaks"])

    def test_ga4_consent_gate_contract(self) -> None:
        self.assertTrue(evaluate_ga4_consent_gate(0, 1))
        self.assertFalse(evaluate_ga4_consent_gate(1, 1))
        self.assertFalse(evaluate_ga4_consent_gate(0, 0))

    def test_day1_paths_cover_robots_sitemap_and_core_hubs(self) -> None:
        self.assertIn("/robots.txt", DAY1_PATHS)
        self.assertIn("/sitemap.xml", DAY1_PATHS)
        self.assertIn("/ko/", DAY1_PATHS)
        self.assertIn("/lol/", DAY1_PATHS)


def main() -> int:
    parser = argparse.ArgumentParser(description="161-C Day 1 live smoke gate")
    parser.add_argument("--base-url", type=str, required=True, help="Target preview or production URL")
    args = parser.parse_args()
    report = probe_base_url(args.base_url)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
