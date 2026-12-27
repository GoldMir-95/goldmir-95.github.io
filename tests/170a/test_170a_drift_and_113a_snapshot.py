#!/usr/bin/env python3
"""170-A — tests/113a 스냅샷 드리프트 · 오버레이 저장 번들 불일치 진단(docs/170a-drift-and-conflicts.md) 회귀 테스트.

    python3 -m pytest tests/170a/test_170a_drift_and_113a_snapshot.py -q

검증 범위
  1) 문서 존재·필수 절·실측 수치(i18n 743→822 · localStorage 87→90 · ANANTA 편입 399→405/155→156/556→558
     · 오버레이 저장 번들 33,889/33,318/31,380 → 35,944/37,557/31,536 · 36,007/37,687/31,536 · 51,200)
  2) 병합 직후 재생성 체크리스트(§2-2) — build_overlay_bundle · build_patch_digest · build_data_manifest · verify_live_deployment
  3) tests/113a 170-A 환경 호환 마커 — I18N_166A_KEYS(79) · ANANTA 마커 · STACK_EXTRA_SQL_DOCS · supabase 허용 2파일
     · MIGRATION_ENV_FIELDS 10필드 · 158a 마커 토큰 보존
  4) 현재 트리 실측 — data/i18n.json 키 수(743/822)가 마커 로직과 일치 · tests/113a 실행 rc 0

읽기 전용: 어떤 파일도 쓰지 않습니다.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC_PATH = ROOT / "docs" / "170a-drift-and-conflicts.md"
DOC = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""
T113_PATH = ROOT / "tests" / "113a" / "test_113a_migration_map.py"
T113 = T113_PATH.read_text(encoding="utf-8") if T113_PATH.exists() else ""


def _i18n_keys() -> tuple:
    src = T113
    at = src.find("I18N_166A_KEYS = (")
    assert at >= 0, "tests/113a 에 I18N_166A_KEYS 누락"
    end = src.find(")\n", at)
    block = src[at + len("I18N_166A_KEYS = "):end + 1]
    return ast.literal_eval(block)


def test_drift_doc_exists_and_sections():
    assert DOC_PATH.exists(), "docs/170a-drift-and-conflicts.md 없음"
    assert len(DOC) > 5000, f"문서가 너무 짧다: {len(DOC)}"
    assert "<<<<<<<" not in DOC and ">>>>>>>" not in DOC
    for head in ("## 1.", "## 2.", "## 3.", "## 4.", "### 1-1", "### 1-2", "### 2-1", "### 2-2"):
        assert head in DOC, f"문서 절 누락: {head}"


def test_drift_doc_measured_numbers():
    for token in ("743", "822", "87", "90", "399", "405", "155", "156", "556", "558",
                  "33,889", "33,318", "31,380", "36,007", "37,687", "31,536",
                  "35,944", "37,557", "51,200", "138 passed · 3 failed", "142 passed · 0 failed",
                  "134 passed · 8 failed", "226 passed · 13 failed", "295 passed · 13 failed"):
        assert token in DOC, f"실측 수치 누락: {token}"
    assert "I18N_166A_KEYS" in DOC and "STACK_EXTRA_SQL_DOCS" in DOC
    assert "verify_live_deployment.py" in DOC and "test_disaster_recovery.py" in DOC
    assert "overlay-app/api/generated" in DOC


def test_regeneration_checklist():
    for token in ("#291", "build_overlay_bundle.py --check", "build_overlay_bundle.py` 로 재생성",
                  "build_patch_digest.py --write", "build_data_manifest.py", "verify_live_deployment.py --url"):
        assert token in DOC, token
    assert "추측 수정 금지" in DOC or "재생성·수정하지 않았다" in DOC


def test_doc_residual_failures_table():
    for token in ("tests/169a", "tests/166a", "tests/164a", "tests/147a", "tests/158a",
                  "tests/162b", "tests/163b", "okHeaders", "lol_baseline_state"):
        assert token in DOC, token


def test_113a_env_compat_markers_present():
    assert T113_PATH.exists()
    keys = _i18n_keys()
    assert len(keys) == 79, f"I18N_166A_KEYS {len(keys)} != 79"
    assert len(set(keys)) == 79
    assert "lol.duo.title" in keys and "tft.buildup.carousel_unverified" in keys and "patch.digest.next_patch" in keys
    for token in ("I18N_166A_KEYS", "_ananta_extra_app", "expected_search_entries", "expected_search_kinds",
                  "expected_search_langs", "expected_sitemap_urls", "expected_sitemap_hreflang",
                  "STACK_EXTRA_SQL_DOCS",
                  "\"scripts/verify_live_deployment.py\"", "\"scripts/test_disaster_recovery.py\"",
                  "\"search_entries\", \"search_kinds\", \"search_langs\"",
                  "\"sitemap_urls\", \"sitemap_hreflang\"", "822"):
        assert token in T113, f"tests/113a 환경 호환 마커 누락: {token}"
    # 158-A 마커 토큰 보존 (tests/158a 가 검사)
    for token in ("expected_localstorage", "expected_fetch", "expected_i18n_strings", "LOL_SOLO_LS_KEYS",
                  "nexa:lol-favs", "nexa:lol-solo:v3", "MIGRATION_ENV_FIELDS", "expected_merged_localstorage"):
        assert token in T113, f"158-A 마커 토큰 누락: {token}"


def test_113a_i18n_marker_matches_current_tree():
    i18n = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))
    strings = i18n.get("strings") or {}
    keys = _i18n_keys()
    hits = sum(1 for k in keys if k in strings)
    ananta_both = ("hub.ananta.card" in strings) and ("hub.ananta.desc" in strings)
    base = 743 if ananta_both else 741
    expected = base + (79 if hits == 79 else 0)
    assert len(strings) == expected, f"i18n {len(strings)} != expected {expected} (hits {hits}/79)"
    assert hits in (0, 79), f"166-A i18n 키가 부분적으로만 있다: {hits}/79"
    assert expected in (743, 822), f"i18n 기준선 밖 값: {expected}"


def test_113a_script_passes_in_current_tree():
    py = sys.executable
    r = subprocess.run([py, str(T113_PATH)], cwd=str(ROOT), capture_output=True, text=True, timeout=180)
    tail = (r.stdout + r.stderr).splitlines()[-3:]
    assert r.returncode == 0, "tests/113a 실패: " + " | ".join(tail)
    assert "0 failed" in r.stdout
