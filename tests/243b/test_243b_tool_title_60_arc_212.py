#!/usr/bin/env python3
"""243-B Queue1 CTR 회귀 테스트 — 도구 Title 60자 이내 2건 + ARC 2.12.0 표기 정합.

    python3 -m pytest tests/243b -q

길이 계산 근거: 렌더링 <title> 은 "{data/tool-pages.json title.ko} · {허브명} · {site_name}"
형식이다(tests/235a test_five_game_tool_pages_title_meta_jsonld_audit 의 단언과 동일).
235-A 감사에서 브랜드 접미 포함 61자(arc-raiders/weapon-loadout-tier)·65자
(maplestory/boss-crystal-calculator)로 기록된 2건을 ≤60자로 줄였다.
279-A: 메이플 계산기 제목은 표시 폭 90 초과(93폭)를 없애기 위해 "· 검은 마법사"를 덜어
58폭(렌더링 52자)으로 — 243-B 의 ≤60자 제약도 그대로 만족한다.
길이는 Python len()(유니코드 코드포인트 수)으로 센다 — 235-A·scripts/audit_seo_indexing.py 와 동일.

버전 근거: data/games/arc-raiders/loadout-compare-v2.json patch_version=2.12.0
(patch_checked_at 2026-12-29, latest_patch.weapon_balance_changes=false) ·
data/patch-pipeline.json arc-raiders version=2.12.0. 2.12.0은 스토어·UI·연구 과제
성격으로 무기 수치 변경이 없어 티어 기준(2.9.0)은 그대로 둔다.
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOL_PAGES = ROOT / "data" / "tool-pages.json"
DOC_099A = ROOT / "docs" / "099a-next-seo-data.md"
DOC_100A = ROOT / "docs" / "100a-next-seo-data.md"
CONFIG = ROOT / "config.json"
ARC_DATA = ROOT / "data" / "games" / "arc-raiders" / "loadout-compare-v2.json"
PATCH_PIPELINE = ROOT / "data" / "patch-pipeline.json"

# (tool id, 허브명, 새 data title, 렌더링 <title> 길이)
CASES = [
    ("arc-raiders-weapon-loadout-tier", "아크 레이더스",
     "아크 레이더스 무기 티어·로드아웃 — 26종 DPS·장갑 관통·탄약 무게", 58),
    ("maplestory-boss-crystal-calculator", "메이플스토리",
     "메이플스토리 주간 보스 결정석 계산기 — 상위 12종·파티 분배", 52),
]


def _read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def _tool(tool_id: str) -> dict:
    tools = json.loads(_read(TOOL_PAGES))["tools"]
    return next(t for t in tools if t["id"] == tool_id)


def _decl(doc: pathlib.Path, marker: str, tool_id: str) -> dict:
    m = re.search(r"<!--\s*" + marker + r":tool-pages-declarations\s*-->\s*```json\s*\n(.*?)\n```",
                  _read(doc), re.S)
    assert m, f"{doc.name} 선언 블록 없음"
    return next(d for d in json.loads(m.group(1)) if d["id"] == tool_id)


def test_rendered_title_within_60() -> None:
    site_name = json.loads(_read(CONFIG))["site_name"]
    assert site_name == "TIERQ"
    for tool_id, hub_label, expected_title, expected_len in CASES:
        title = _tool(tool_id)["title"]["ko"]
        assert title == expected_title, (tool_id, title)
        rendered = f"{title} · {hub_label} · {site_name}"
        assert len(rendered) == expected_len, (tool_id, len(rendered), rendered)
        assert len(rendered) <= 60, (tool_id, len(rendered), rendered)


def test_docs_declaration_matches_tool_pages() -> None:
    pairs = [("arc-raiders-weapon-loadout-tier", DOC_100A, "100A-DATA"),
             ("maplestory-boss-crystal-calculator", DOC_099A, "099A-DATA")]
    for tool_id, doc, marker in pairs:
        tool, decl = _tool(tool_id), _decl(doc, marker, tool_id)
        assert decl["title"]["ko"] == tool["title"]["ko"], tool_id
        assert decl["description"]["ko"] == tool["description"]["ko"], tool_id


def test_arc_version_212_consistent_with_actual_data() -> None:
    # 실제 데이터 대조: 공식 최신 2.12.0(2026-12-29), 무기 밸런스 변경 없음
    arc = json.loads(_read(ARC_DATA))
    assert arc["patch_version"] == "2.12.0" and arc["patch_checked_at"] == "2026-12-29"
    assert arc["latest_patch"]["version"] == "2.12.0"
    assert arc["latest_patch"]["weapon_balance_changes"] is False
    pipeline = json.loads(_read(PATCH_PIPELINE))
    assert pipeline["games"]["arc-raiders"]["version"] == "2.12.0"

    desc = _tool("arc-raiders-weapon-loadout-tier")["description"]["ko"]
    assert desc.endswith("2.12.0 기준."), desc
    assert "2.11.0" not in desc

    doc = _read(DOC_100A)
    # 옛 기준 문구 잔존 0 (역사적 패치 목록의 2.11.0 언급 자체는 허용)
    assert "2.11.0 기준" not in doc
    assert "2.9.0~2.11.0" not in doc
    assert '"hub_basis_version": "2.12.0"' in doc
    assert '"hub_basis_date": "2026-12-29"' in doc
    assert '"hub_tier_basis": "2.9.0"' in doc  # 티어 기준은 수치 변경 없어 유지
    assert "최신 패치 2.9.0~2.12.0에서 무기 밸런스가 바뀌었나요?" in doc
    assert "https://arcraiders.com/news/store-update-2-12-0" in doc
