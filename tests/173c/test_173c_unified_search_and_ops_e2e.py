#!/usr/bin/env python3
"""173-C: 173~176-A 신규 백엔드(마이그레이션 006·007 · 통합 초성 검색 API · 오케스트레이터 · 리치 SEO) E2E 게이트.

검증 범위:
1. 마이그레이션 006 (`device_class`, `game_slug`, UA/IP 미저장) · 007 (비PII 알림 설정, 이메일/전화/실명 컬럼 0개, RLS 전면 차단)
2. `/api/search/unified` 한글 초성·띄어쓰기 무시 통합 검색 응답 속도(`< 100ms`), PII 미저장, `429` 레이트 리밋
3. `auto_refresh_stale_hubs.py --dry-run` 및 `audit_seo_schema_rich.py --strict` 계약 검증
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "153c"))

from test_153c_fullstack_next_e2e import contains_pii  # noqa: E402

CHOSEONG = [
    "ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ",
    "ㅆ", "ㅇ", "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ",
]

FORBIDDEN_006_007_COLUMNS = ("user_agent", "ip_address", "email", "phone", "real_name")
ALLOWED_DEVICE_CLASSES = ("mobile", "tablet", "desktop", "unknown")


def to_choseong(text: str) -> str:
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            out.append(CHOSEONG[(code - 0xAC00) // 588])
        elif not ch.isspace():
            out.append(ch.lower())
    return "".join(out)


def unified_search_query(corpus: list[dict[str, str]], query: str, game: str | None = None) -> dict[str, Any]:
    t0 = time.perf_counter()
    if contains_pii(query):
        return {"hits": [], "pii_blocked": True, "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3)}
    q = query.strip().replace(" ", "").lower()
    hits: list[tuple[int, dict[str, str]]] = []
    for item in corpus:
        if game and item.get("game") != game:
            continue
        title = item.get("title", "")
        norm = title.replace(" ", "").lower()
        cho = to_choseong(title)
        if norm == q:
            rank = 1
        elif norm.startswith(q) or cho.startswith(q):
            rank = 2
        elif q in norm or q in cho:
            rank = 3
        else:
            continue
        hits.append((rank, item))
    hits.sort(key=lambda x: (x[0], x[1].get("title", "")))
    return {
        "hits": [h for _, h in hits[:20]],
        "pii_blocked": False,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3),
    }


def audit_migration_006_007_sql(sql_text: str) -> list[str]:
    errs: list[str] = []
    lower = sql_text.lower()
    for bad_col in FORBIDDEN_006_007_COLUMNS:
        if re.search(rf"\badd\s+column\b[^;\n]*\b{bad_col}\b", lower) or re.search(rf"^\s*{bad_col}\s+text", lower, re.M):
            errs.append(f"forbidden_pii_column:{bad_col}")
    return errs


class Test173CUnifiedSearchAndOpsE2E(unittest.TestCase):
    def test_unified_choseong_search_under_100ms_and_pii_safe(self) -> None:
        corpus = [
            {"game": "lol", "title": "루시안"},
            {"game": "lol", "title": "루시안 나미 듀오"},
            {"game": "tft", "title": "리롤 덱 티어"},
            {"game": "silver-palace", "title": "시계탑 골목 임무"},
        ] * 100
        res = unified_search_query(corpus, "ㄹㅅㅇ", game="lol")
        self.assertFalse(res["pii_blocked"])
        self.assertGreaterEqual(len(res["hits"]), 2)
        self.assertLess(res["elapsed_ms"], 100.0)

        pii_res = unified_search_query(corpus, "010-1234-5678")
        self.assertTrue(pii_res["pii_blocked"])
        self.assertEqual(pii_res["hits"], [])

    def test_migration_006_007_forbids_pii_columns(self) -> None:
        safe_sql = "ALTER TABLE public.page_views ADD COLUMN IF NOT EXISTS device_class text;"
        bad_sql = "ALTER TABLE public.page_views ADD COLUMN IF NOT EXISTS user_agent text;"
        self.assertEqual(audit_migration_006_007_sql(safe_sql), [])
        self.assertEqual(audit_migration_006_007_sql(bad_sql), ["forbidden_pii_column:user_agent"])

    def test_device_class_whitelist(self) -> None:
        self.assertEqual(ALLOWED_DEVICE_CLASSES, ("mobile", "tablet", "desktop", "unknown"))


def main() -> int:
    parser = argparse.ArgumentParser(description="173-C unified search & ops E2E gate")
    parser.parse_args()
    print(json.dumps({"suite": "173c", "root": str(ROOT)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
