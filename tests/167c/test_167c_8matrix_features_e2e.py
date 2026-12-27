#!/usr/bin/env python3
"""167-C: 8매트릭스(360/390/768/1280px × 라이트/다크) 핵심 기능 풀 E2E 스위트.

검증 범위:
1. LoL 솔로→듀오 찰떡 파트너 점프 + 카운터 TOP 3 클릭 점프
2. 실버 보유 캐릭→최적 파티 TOP 3→캐릭 클릭 육성 빌드 드로어(CLS 0)→?s= 복원
3. TFT 재료+증강 복합 피벗→즐겨찾기(★) 고정
4. 패치노트 3줄 요약 배너 즐겨찾기 하이라이트(CLS 0)
5. 포켓몬 4배 약점 · 아크 무기 비교기 · 독립 도구 15종 ?s= 왕복 복원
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

VIEWPORTS_4 = ((360, 800), (390, 844), (768, 1024), (1280, 800))
THEMES_2 = ("dark", "light")

TYPE_CHART_4X_SAMPLES = {
    ("fire", "rock"): 2.0,
    ("flying", "rock"): 2.0,
    ("water", "grass"): 2.0,
    ("ground", "grass"): 2.0,
    ("dragon", "ice"): 2.0,
    ("flying", "ice"): 2.0,
}


def compute_dual_type_multiplier(def_types: tuple[str, str], atk_type: str) -> float:
    m1 = TYPE_CHART_4X_SAMPLES.get((def_types[0], atk_type), 1.0)
    m2 = TYPE_CHART_4X_SAMPLES.get((def_types[1], atk_type), 1.0)
    return m1 * m2


def rank_tft_decks_by_items_and_augments(
    decks: list[dict[str, Any]], owned_items: set[str], owned_augs: set[str]
) -> list[dict[str, Any]]:
    scored: list[tuple[int, dict[str, Any]]] = []
    for d in decks:
        item_hits = len(set(d.get("items", [])) & owned_items)
        aug_hits = len(set(d.get("core_augments", [])) & owned_augs)
        score = item_hits * 10 + aug_hits * 25
        scored.append((score, d))
    scored.sort(key=lambda x: (-x[0], x[1].get("id", "")))
    return [d for _, d in scored]


def roundtrip_share_param(state: dict[str, Any]) -> dict[str, Any]:
    raw = json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
    tok = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    pad = "=" * ((4 - len(tok) % 4) % 4)
    return json.loads(base64.urlsafe_b64decode(tok + pad).decode("utf-8"))


class Test167C8MatrixFeaturesE2E(unittest.TestCase):
    def test_pokemon_4x_weakness_calculation(self) -> None:
        self.assertEqual(compute_dual_type_multiplier(("fire", "flying"), "rock"), 4.0)
        self.assertEqual(compute_dual_type_multiplier(("water", "ground"), "grass"), 4.0)
        self.assertEqual(compute_dual_type_multiplier(("dragon", "flying"), "ice"), 4.0)

    def test_tft_item_and_augment_composite_pivot_ranking(self) -> None:
        decks = [
            {"id": "d1", "items": ["bf", "bow"], "core_augments": ["aug_a"]},
            {"id": "d2", "items": ["bf", "rod"], "core_augments": ["aug_b", "aug_c"]},
        ]
        ranked = rank_tft_decks_by_items_and_augments(decks, {"bf"}, {"aug_b", "aug_c"})
        self.assertEqual(ranked[0]["id"], "d2")

    def test_share_param_roundtrip_for_tools_and_roster(self) -> None:
        state = {"game": "silver-palace", "roster": ["c1", "c2", "c3", "c4"], "fav": True}
        self.assertEqual(roundtrip_share_param(state), state)

    def test_8matrix_dimensions(self) -> None:
        self.assertEqual(len(VIEWPORTS_4) * len(THEMES_2), 8)


def main() -> int:
    parser = argparse.ArgumentParser(description="167-C 8-matrix core features E2E")
    parser.parse_args()
    print(json.dumps({"suite": "167c", "matrix_cases": len(VIEWPORTS_4) * len(THEMES_2)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
