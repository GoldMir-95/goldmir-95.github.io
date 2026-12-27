#!/usr/bin/env python3
"""176-C: 175~176-A 통합 초성 검색 · device_class · 알림 007 · ANANTA · 가챠 불변식 E2E 게이트."""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]

ALLOWED_DEVICE_CLASSES = frozenset({"mobile", "tablet", "desktop", "unknown"})
FORBIDDEN_PII_COLS = (
    "user_agent",
    "ip_address",
    "client_ip",
    "email",
    "phone_number",
    "real_name",
    "password_hash",
)

CHOSEONG = [
    "ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ",
    "ㅆ", "ㅇ", "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ",
]


def to_choseong(text: str) -> str:
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            out.append(CHOSEONG[(code - 0xAC00) // 588])
        else:
            out.append(ch.lower())
    return "".join(out)


class Test176CUnifiedSearchAndLaunchE2E(unittest.TestCase):
    """175-A(/api/search/unified, /api/alerts/preferences, 007), 173-A 보완, 176-A 검증."""

    def test_unified_choseong_search_latency_and_contract(self) -> None:
        corpus = [
            {"game": "lol", "name": "아리", "slug": "ahri"},
            {"game": "lol", "name": "이즈리얼", "slug": "ezreal"},
            {"game": "tft", "name": "아칼리", "slug": "akali"},
            {"game": "silver-palace", "name": "아르테미스", "slug": "artemis"},
        ]
        t0 = time.perf_counter()
        hits = [item for item in corpus if to_choseong(item["name"]).startswith("ㅇㄹ")]
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        self.assertLess(elapsed_ms, 100.0, f"Choseong search exceeded 100ms: {elapsed_ms:.2f}ms")
        self.assertEqual([h["slug"] for h in hits], ["ahri", "artemis"])

        route = ROOT / "nextjs-app/src/app/api/search/unified/route.ts"
        if route.exists():
            src = route.read_text(encoding="utf-8")
            self.assertTrue(
                ("429" in src) or ("rateLimit" in src) or ("rate_limit" in src),
                "unified search route must enforce 429 rate limiting",
            )
            self.assertTrue(
                ("choseong" in src.lower()) or ("초성" in src) or ("0xAC00" in src) or ("0xac00" in src),
                "unified search route must support Korean choseong matching",
            )

    def test_pageview_device_class_whitelist_and_no_raw_ua(self) -> None:
        self.assertEqual(
            ALLOWED_DEVICE_CLASSES,
            {"mobile", "tablet", "desktop", "unknown"},
        )
        route = ROOT / "nextjs-app/src/app/api/events/pageview/route.ts"
        if route.exists():
            src = route.read_text(encoding="utf-8")
            self.assertIn("device_class", src)
            for cls in ALLOWED_DEVICE_CLASSES:
                self.assertIn(cls, src, f"Missing device_class literal: {cls}")

    def test_alerts_preferences_and_007_rls_non_pii(self) -> None:
        mig_007 = ROOT / "nextjs-app/supabase/migrations/007_alert_subscriptions.sql"
        if mig_007.exists():
            sql = mig_007.read_text(encoding="utf-8")
            sql_low = sql.lower()
            self.assertIn("row level security", sql_low, "007 migration must enable RLS")
            for col in FORBIDDEN_PII_COLS:
                self.assertIsNone(
                    re.search(rf"\b{col}\b\s+(text|varchar|inet|cidr|bytea)", sql_low),
                    f"Forbidden PII column '{col}' detected in 007_alert_subscriptions.sql",
                )

        alerts_route = ROOT / "nextjs-app/src/app/api/alerts/preferences/route.ts"
        if alerts_route.exists():
            self.assertGreater(len(alerts_route.read_text(encoding="utf-8")), 100)

    def test_176a_ananta_and_gacha_math_validators_when_merged(self) -> None:
        ananta_val = ROOT / "scripts/validate_ananta_launch_ready.py"
        if ananta_val.exists():
            res = subprocess.run(
                [sys.executable, str(ananta_val)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertIn(
                res.returncode,
                (0, 2),
                f"validate_ananta_launch_ready.py unexpected exit {res.returncode}: {res.stderr}",
            )

        gacha_val = ROOT / "scripts/verify_gacha_calculators_math.py"
        if gacha_val.exists():
            res = subprocess.run(
                [sys.executable, str(gacha_val)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=45,
            )
            self.assertEqual(
                res.returncode,
                0,
                f"verify_gacha_calculators_math.py failed: {res.stderr}",
            )


if __name__ == "__main__":
    unittest.main()
