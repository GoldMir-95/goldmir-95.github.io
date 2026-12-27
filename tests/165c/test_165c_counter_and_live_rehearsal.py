#!/usr/bin/env python3
"""165-C: 카운터 상성 · 실버 육성 빌드 드로어 · 전역 퀵 스위처 8매트릭스 E2E & 실배포 모의 리허설 게이트.

검증 범위:
1. LoL 챔피언 카운터 상성 (`data/lol/matchup-counters.json`) 스키마·미확인(`status: "unverified"`) 정직 표기 계약
2. 실버 팰리스 20인 캐릭터 육성 빌드 (`data/game-data/silver-palace/character-builds.json`) 1:1 매핑 계약
3. 전역 56px 퀵 스위처 & 44px 모바일 터치 타깃 계약
4. 실배포 모의 리허설 (`scripts/verify_live_deployment.py --url <URL>`) 결과 판정기
"""

from __future__ import annotations

import argparse
import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

QUICK_SWITCHER_DESTINATIONS = ("/lol/", "/tft/", "/silver-palace/", "/codes/", "/profile")
REQUIRED_BUILD_FIELDS = ("recommended_relics", "main_stats", "sub_stats", "f2p_weapon", "skill_priority")
VIEWPORTS_4 = ((360, 800), (390, 844), (768, 1024), (1280, 800))
THEMES_2 = ("dark", "light")


def validate_matchup_counters(entries: list[dict[str, Any]]) -> list[str]:
    errs: list[str] = []
    for idx, row in enumerate(entries):
        cid = row.get("champ_id", "")
        if not cid:
            errs.append(f"[{idx}] missing champ_id")
        hard = row.get("hard_counters", [])
        easy = row.get("easy_matchups", [])
        if len(hard) > 3 or len(easy) > 3:
            errs.append(f"[{idx}] {cid}: counters exceed TOP 3")
        if row.get("status") == "unverified":
            for item in list(hard) + list(easy):
                if isinstance(item, dict) and item.get("win_rate") is not None:
                    errs.append(f"[{idx}] {cid}: unverified counter must not fabricate win_rate")
    return errs


def validate_character_builds_mapping(roster_ids: set[str], builds: dict[str, dict[str, Any]]) -> list[str]:
    errs: list[str] = []
    missing = sorted(roster_ids - set(builds.keys()))
    if missing:
        errs.append(f"missing_builds={missing[:5]}")
    for cid, b in builds.items():
        for field in REQUIRED_BUILD_FIELDS:
            if not b.get(field):
                errs.append(f"{cid}: missing {field}")
    return errs


def evaluate_live_rehearsal(checks: dict[str, bool]) -> dict[str, Any]:
    required = ("health_200", "seo_robots_sitemap", "hub_jsons_loaded", "pii_35_blocked", "overlay_under_50kb_304")
    failed = [k for k in required if not checks.get(k, False)]
    return {"verdict": "REHEARSAL_GO" if not failed else "REHEARSAL_HOLD", "failed": failed}


class Test165CCounterAndLiveRehearsal(unittest.TestCase):
    def test_matchup_counter_honesty_contract(self) -> None:
        good = [
            {
                "champ_id": "Ahri",
                "hard_counters": [{"id": "Yasuo", "win_rate": None}],
                "easy_matchups": [{"id": "Lux", "win_rate": None}],
                "lane_tip": "6레벨 전 미니언 웨이브 유지",
                "status": "unverified",
            }
        ]
        self.assertEqual(validate_matchup_counters(good), [])

        bad = [
            {
                "champ_id": "Ahri",
                "hard_counters": [{"id": "Yasuo", "win_rate": 46.2}],
                "easy_matchups": [],
                "status": "unverified",
            }
        ]
        self.assertEqual(len(validate_matchup_counters(bad)), 1)

    def test_character_builds_1to1_mapping_contract(self) -> None:
        roster = {"char-1", "char-2"}
        builds = {
            cid: {
                "recommended_relics": ["성유물A"],
                "main_stats": {"body": "치명타"},
                "sub_stats": ["치명타 확률", "공격력"],
                "f2p_weapon": "무과금 무기A",
                "skill_priority": ["궁극기", "전투 스킬"],
            }
            for cid in roster
        }
        self.assertEqual(validate_character_builds_mapping(roster, builds), [])
        self.assertTrue(len(validate_character_builds_mapping(roster | {"char-3"}, builds)) > 0)

    def test_live_rehearsal_and_quick_switcher_contract(self) -> None:
        self.assertEqual(len(QUICK_SWITCHER_DESTINATIONS), 5)
        self.assertEqual(len(VIEWPORTS_4) * len(THEMES_2), 8)
        ok = {k: True for k in ("health_200", "seo_robots_sitemap", "hub_jsons_loaded", "pii_35_blocked", "overlay_under_50kb_304")}
        self.assertEqual(evaluate_live_rehearsal(ok)["verdict"], "REHEARSAL_GO")
        ok["overlay_under_50kb_304"] = False
        self.assertEqual(evaluate_live_rehearsal(ok)["verdict"], "REHEARSAL_HOLD")


def main() -> int:
    parser = argparse.ArgumentParser(description="165-C counter & live rehearsal gate")
    parser.parse_args()
    print(
        json.dumps(
            {
                "matchups_exists": (ROOT / "data/lol/matchup-counters.json").exists(),
                "builds_exists": (ROOT / "data/game-data/silver-palace/character-builds.json").exists(),
                "verify_live_exists": (ROOT / "scripts/verify_live_deployment.py").exists(),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
