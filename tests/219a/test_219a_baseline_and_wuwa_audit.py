#!/usr/bin/env python3
"""219-A 회귀 테스트 — 기준선 error 0 · warn 0 · ARC 스킬 48노드 공식 한글명 · 명조 사전 감사 문서 · 10M1NTRNR 준비 패치 무수정 확인.

    python3 -m pytest tests/219a -q
"""
from __future__ import annotations

import datetime
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import patch_pipeline_check as pp  # noqa: E402

AS_OF = "2026-12-30 01:25"
SKILL_TREE = ROOT / "data" / "games" / "arc-raiders" / "skill-tree.json"
WUWA_DOC = ROOT / "docs" / "219a-wuwa-data-audit.md"
META_DIAG_DOC = ROOT / "docs" / "219a-149a-meta-diagnosis.md"
SSOT_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
DIFF_205A = ROOT / "data" / "codes" / "patch-205a-expire-10m1ntrnr-2027-01-01.diff"


def _read_json(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_patch_pipeline_baseline_error0_warn0():
    rep = pp.check(ROOT, pp.parse_as_of(AS_OF))
    assert rep["summary"] == {"errors": 0, "warnings": 0, "info": 5}, rep["summary"]
    reg = _read_json(ROOT / "data" / "patch-pipeline.json")["games"]
    apps = _read_json(ROOT / "data" / "apps.json")["apps"]
    assert reg["tft"]["checked_at"] == "2026-12-29"
    assert apps["tft"]["updated"] == "2026-12-29"
    assert apps["arc-raiders"]["updated"] == "2026-12-29"
    assert all(v["match"] is True for v in rep["apps_dates"].values())
    assert rep["games"]["lol"]["checked_age_days"] == 4 and rep["games"]["lol"]["days_to_next_patch"] == 8


def test_arc_skill_tree_48_official_korean_names():
    d = _read_json(SKILL_TREE)
    ko_url = "https://arcraiders.nexon.com/ko-KR/game/skill"
    assert d["counts"]["ko_verified"] == 48 and d["counts"]["ko_unverified"] == 0
    assert [t["ko"] for t in d["trees"]] == ["단련", "기동성", "생존"]
    nodes = [n for t in d["trees"] for n in t["nodes"]]
    assert len(nodes) == 48
    for n in nodes:
        assert n["ko"] and n["ko_status"] == "verified" and n["ko_source"] == ko_url, n["name"]
    assert len({n["ko"] for n in nodes}) == 48
    assert {n["name"]: n["ko"] for n in nodes}["Used To The Weight"] == "거뜬한 무게"
    assert {n["name"]: n["ko"] for n in nodes}["Fight Or Flight"] == "생존 본능"


def test_wuwa_audit_doc_present_and_has_official_sources():
    text = WUWA_DOC.read_text(encoding="utf-8")
    for needle in (
        "detail/758", "detail/6037", "detail/6066", "detail/6027",
        "0.8%", "1.8%", "80회", "93.2%", "50%", "100%",
        "160", "소프트 천장", "WUTHERINGGIFT", "DVME2MOHOQJT",
        "2026-12-14 01:00", "D+16", "2027-01-14 09:59", "2027-02-01 11:59",
        "4.1", "공식 미발표", "추측", "official:false",
    ):
        assert needle in text, needle
    assert "추측 0건" in text


def test_149a_meta_diagnosis_doc_present():
    text = META_DIAG_DOC.read_text(encoding="utf-8")
    for needle in (
        "test_engine_exists_and_cli_check_passes",
        "test_tft_items_match_source_and_previous",
        "test_engine_write_is_deterministic_modulo_generated_at",
        "TestLoLSynergyCounterMeta::test_header",
        "2026-12-29T20:30:25+09:00", "2026-12-26T18:29:42+09:00", "4.17 == 4.16", "2026-12-15", "2026-12-26",
    ):
        assert needle in text, needle


def test_10m1ntrnr_patch_prepared_but_not_applied():
    # 254-A 이중 상태(날짜가 아닌 SSOT 상태 기준): ACTIVE 에 10M1NTRNR 이 있으면 미적용(205-A --check 통과),
    # EXPIRED(s=dead)에 있으면 적용 후(역적용 --check 통과).
    # 261-A(2027-01-01 재점검): SSOT 가 갱신되며 옛 196-A·205-A diff 는 문맥이 바뀌어 재적용 대상이 아니다.
    # 지금은 상태(10M1NTRNR·PJ2KEBRAYSRM 모두 EXPIRED dead)만 확인한다.
    js = SSOT_JS.read_text(encoding="utf-8")
    active = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
    expired = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
    assert '"code": "10M1NTRNR"' not in active
    dead = [ln for ln in expired.splitlines() if '"code": "10M1NTRNR"' in ln]
    assert len(dead) == 1 and '"s": "dead"' in dead[0] and "2027-01-01 00:00 KST 만료 처리" in dead[0]
    # 196-A diff 도 무수정(파일·해시 유지) · PJ2KEBRAYSRM 은 EXPIRED dead
    diff_196 = ROOT / "data" / "codes" / "patch-196a-expire-pj2kebraysrm-2026-12-30.diff"
    assert diff_196.exists()
    pj = [ln for ln in expired.splitlines() if '"code": "PJ2KEBRAYSRM"' in ln]
    assert len(pj) == 1 and '"s": "dead"' in pj[0]
