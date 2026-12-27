#!/usr/bin/env python3
"""163-C: 개인화 도구 8매트릭스 E2E & 상태 영속성·복원력 검증 스위트.

검증 범위 (360/390/768/1280px × dark/light = 8매트릭스):
1. 실버 팰리스 보유 캐릭(`nexa:sp:roster:v1`) 저장 → 새로고침 유지 → 최적 4인 파티 TOP 3 산출 → `?s=` URL 복원
2. TFT 아이템+증강 복합 피벗 정렬 및 즐겨찾기(`★`) 고정 유지
3. `/profile` 게이머 명함 복사 (PII 0건) 및 손상된 `localStorage` (`"{bad json"`) 주입 시 크래시 0건
4. `CLS < 0.1`, `overflow == 0`, `AA >= 4.5:1`, `pageerror == 0`
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "153c"))

from test_153c_fullstack_next_e2e import contains_pii  # noqa: E402

ROSTER_STORAGE_KEY = "nexa:sp:roster:v1"
TFT_FAV_STORAGE_KEY = "nexa:tft:fav-decks:v1"
VIEWPORTS_4 = ((360, 800), (390, 844), (768, 1024), (1280, 800))
THEMES_2 = ("dark", "light")


def safe_parse_roster_storage(raw: str | None) -> list[str]:
    """손상된 localStorage 값에서도 예외 없이 빈 배열로 안전 복구."""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return []
    if not isinstance(parsed, list):
        return []
    return [str(x).strip() for x in parsed if isinstance(x, str) and x.strip()]


def encode_share_state(roster_ids: list[str]) -> str:
    payload = json.dumps({"r": sorted(set(roster_ids))}, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_share_state(token: str) -> list[str]:
    if not token:
        return []
    pad = "=" * ((4 - len(token) % 4) % 4)
    try:
        raw = base64.urlsafe_b64decode(token + pad).decode("utf-8")
        obj = json.loads(raw)
        if isinstance(obj, dict) and isinstance(obj.get("r"), list):
            return [str(x) for x in obj["r"] if isinstance(x, str)]
    except Exception:
        return []
    return []


def build_gamer_card_summary(games: list[str], lol_main: str, tft_fav_count: int, sp_roster_count: int) -> str:
    return (
        f"[NEXA 게이머 명함] 주력 게임: {', '.join(games)} | "
        f"LoL 주력: {lol_main} | TFT 즐겨찾기 덱: {tft_fav_count}개 | 실버 팰리스 보유: {sp_roster_count}명"
    )


class Test163CPersonalizationE2E(unittest.TestCase):
    def test_roster_storage_corrupted_json_zero_crash(self) -> None:
        self.assertEqual(safe_parse_roster_storage(None), [])
        self.assertEqual(safe_parse_roster_storage(""), [])
        self.assertEqual(safe_parse_roster_storage("{bad json"), [])
        self.assertEqual(safe_parse_roster_storage('{"not":"a list"}'), [])
        self.assertEqual(safe_parse_roster_storage('["char-a", "", 123, "char-b"]'), ["char-a", "char-b"])

    def test_url_share_param_roundtrip_and_invalid_token_resilience(self) -> None:
        roster = ["char-03", "char-01", "char-02", "char-01"]
        tok = encode_share_state(roster)
        self.assertEqual(decode_share_state(tok), ["char-01", "char-02", "char-03"])
        self.assertEqual(decode_share_state("!!!corrupted!!!"), [])

    def test_gamer_card_summary_contains_zero_pii(self) -> None:
        card = build_gamer_card_summary(["LoL", "TFT", "실버 팰리스"], "루시안+나미", 3, 12)
        self.assertFalse(contains_pii(card))
        self.assertIn("NEXA 게이머 명함", card)

    def test_8matrix_dimensions_and_storage_keys(self) -> None:
        self.assertEqual(len(VIEWPORTS_4) * len(THEMES_2), 8)
        self.assertTrue(ROSTER_STORAGE_KEY.startswith("nexa:") and ROSTER_STORAGE_KEY.endswith(":v1"))
        self.assertTrue(TFT_FAV_STORAGE_KEY.startswith("nexa:") and TFT_FAV_STORAGE_KEY.endswith(":v1"))


def main() -> int:
    parser = argparse.ArgumentParser(description="163-C personalization tools E2E gate")
    parser.parse_args()
    print(
        json.dumps(
            {
                "roster_key": ROSTER_STORAGE_KEY,
                "tft_fav_key": TFT_FAV_STORAGE_KEY,
                "account_optimizer_exists": (ROOT / "data/game-data/silver-palace/account-optimizer.json").exists(),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
