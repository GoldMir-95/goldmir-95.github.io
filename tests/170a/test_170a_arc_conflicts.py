#!/usr/bin/env python3
"""170-A — 아크 레이더스 무기 수치 충돌 9건 대조 리포트(docs/170a-arc-conflict-resolution.md) 회귀 테스트.

    python3 -m pytest tests/170a/test_170a_arc_conflicts.py -q

검증 범위
  1) 문서 존재·필수 절(요약 · numeric_conflict 4건 · unit_mismatch_candidate 5건 · 권장안 확정 · 재현)
  2) 9건 대조 — 무기·필드·허브값·위키값·분류·"허브 유지" 권장안이 문서에 있다
  3) 허브 실측 대조 — site/extra/arc-raiders/index.html `#arc-data.weapons[]` 의 hub 값이 문서와 일치
  4) PR #308 v3 JSON(`data/games/arc-raiders/weapons-loadouts-maps-v3.json`)이 있으면
     `crosscheck_summary.conflicts[]` 9건과 1:1 대조 · 없으면(병합 전) 이 부분만 skip

읽기 전용: 어떤 파일도 쓰지 않습니다.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOC_PATH = ROOT / "docs" / "170a-arc-conflict-resolution.md"
DOC_RAW = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""
DOC = DOC_RAW.replace("\\|", "|")
HUB_PATH = ROOT / "site" / "extra" / "arc-raiders" / "index.html"
V3_PATH = ROOT / "data" / "games" / "arc-raiders" / "weapons-loadouts-maps-v3.json"

# PR #308 v3 JSON crosscheck_summary.conflicts[] 실측 9건 (weapon, field, hub, wiki_raw, classification, wiki_has_rpm_unit)
EXPECTED = [
    ("Bettina", "range", 51.3, "52.3", "numeric_conflict", None),
    ("Hairpin", "rpm", 54.0, "55 | 60 | 64 | 67 RPM", "numeric_conflict", True),
    ("Venator", "rpm", 228.0, "225, 225, 275, 300 Rpm", "numeric_conflict", True),
    ("Torrente", "rpm", 800.0, "808 Rpm", "numeric_conflict", True),
    ("Arpeggio", "rpm", 284.0, "18.3", "unit_mismatch_candidate", False),
    ("Ferro", "rpm", 20.0, "6.6", "unit_mismatch_candidate", False),
    ("Aphelion", "rpm", 170.0, "9 [ 1 ]", "unit_mismatch_candidate", False),
    ("Jupiter", "rpm", 22.0, "7.67", "unit_mismatch_candidate", False),
    ("Equalizer", "rpm", 600.0, "33.33", "unit_mismatch_candidate", False),
]


def test_doc_exists_and_sections():
    assert DOC_PATH.exists(), "docs/170a-arc-conflict-resolution.md 없음"
    assert len(DOC_RAW) > 3000, f"문서가 너무 짧다: {len(DOC_RAW)}"
    assert re.search(r"^(<<<<<<<|=======|>>>>>>>)", DOC_RAW, re.M) is None
    for head in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5."):
        assert head in DOC_RAW, head
    assert "추측 수정 금지" in DOC_RAW
    assert "numeric_conflict" in DOC_RAW and "unit_mismatch_candidate" in DOC_RAW


def test_doc_lists_all_nine_conflicts():
    for weapon, field, hub, wiki, cls, _ in EXPECTED:
        assert weapon in DOC, weapon
        assert wiki in DOC, f"{weapon} 위키값 누락: {wiki}"
        assert cls in DOC, cls
    assert "| **4** |" in DOC and "| **5** |" in DOC
    # 허브 값
    for token in ("**51.3**", "**54**", "**228**", "**800**", "**284**", "**20**", "**170**", "**22**", "**600**"):
        assert token in DOC, token
    # 분류별 개수 설명
    assert "충돌 9건" in DOC


def test_doc_recommendations_keep_hub_value():
    for token in ("**허브 51.3 유지**", "**허브 54 유지**", "**허브 228 유지**", "**허브 800 유지**",
                  "**허브 284 유지**", "**허브 20 유지**", "**허브 170 유지**", "**허브 22 유지**", "**허브 600 유지**"):
        assert token in DOC, f"권장안 누락: {token}"
    assert "변환·덮어쓰기 금지" in DOC
    assert "verified_with_conflict" in DOC
    assert "wiki_has_rpm_unit: false" in DOC


def _hub_weapons() -> dict:
    html = HUB_PATH.read_text(encoding="utf-8")
    m = re.search(r'<script[^>]*id="arc-data"[^>]*>(.*?)</script>', html, re.S)
    assert m, "허브 #arc-data 스크립트 없음"
    data = json.loads(m.group(1))
    return {w["n"]: w for w in data["weapons"]}


def test_hub_values_match_doc():
    hub = _hub_weapons()
    for weapon, field, value, _wiki, _cls, _unit in EXPECTED:
        assert weapon in hub, f"허브에 {weapon} 없음"
        w = hub[weapon]
        raw = w[field]
        assert float(raw) == pytest.approx(value), f"{weapon}.{field} 허브 {raw} != 문서 {value}"
    # 문서에 적은 허브 raw 문자열(rpm) 도 확인
    for weapon in ("Hairpin", "Venator", "Torrente", "Arpeggio", "Ferro", "Aphelion", "Jupiter", "Equalizer"):
        assert hub[weapon]["rpm"] == str(int(EXPECTED_BY_NAME[weapon]["hub"])), f"{weapon} rpm raw 불일치"


EXPECTED_BY_NAME = {w: {"field": f, "hub": h} for (w, f, h, _wi, _c, _u) in EXPECTED}


def test_v3_json_conflicts_match_doc_or_skip():
    if not V3_PATH.exists():
        pytest.skip("PR #308 v3 JSON 미병합 — crosscheck 9건 JSON 대조는 PR #308 병합 후 실행")
    data = json.loads(V3_PATH.read_text(encoding="utf-8"))
    conflicts = (data.get("crosscheck_summary") or {}).get("conflicts") or []
    assert len(conflicts) == 9, f"v3 conflicts {len(conflicts)} != 9"
    by = {(c["weapon"], c["field"]): c for c in conflicts}
    for weapon, field, hub, wiki, cls, unit in EXPECTED:
        assert (weapon, field) in by, f"v3 에 {weapon}.{field} 없음"
        c = by[(weapon, field)]
        assert float(c["hub"]) == pytest.approx(hub), f"{weapon}.{field} hub {c['hub']} != {hub}"
        assert str(c["wiki"]) == wiki, f"{weapon}.{field} wiki {c['wiki']!r} != {wiki!r}"
        assert c["classification"] == cls
        if unit is not None:
            assert bool(c.get("wiki_has_rpm_unit")) is unit
        assert c.get("treatment") == "hub 유지 · 후속 검토"
    assert (data.get("crosscheck_summary") or {}).get("weapons") == 26
    fc = (data.get("crosscheck_summary") or {}).get("field_counts") or {}
    assert fc.get("numeric_conflict") == 4 and fc.get("unit_mismatch_candidate") == 5
    summary = data.get("summary") or {}
    assert summary.get("conflict_count") == 9 and summary.get("weapons") == 26
    assert len((data.get("crosscheck_summary") or {}).get("conflict_weapons") or []) == 9
