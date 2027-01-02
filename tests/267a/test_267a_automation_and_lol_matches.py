#!/usr/bin/env python3
"""267-A 회귀 테스트 — 자동화 고도화(D-3 사전 예고·updated 갱신 후보·TFT SSOT 연결) + LoL Match-V5.

    python3 -m pytest tests/267a -q
    python3 tests/267a/test_267a_automation_and_lol_matches.py

검증 범위
  1) auto_refresh D-3 사전 예고 — 18~20일 경과 info(CI 비차단) · 21일 초과 warn · sts2 포함
  2) auto_refresh updated 갱신 후보 — 공식 뉴스 확인·패치 변동 없음 → info 후보(조치 필요 아님)
  3) auto_refresh CLI JSON — renewal_candidates 포함 · 하위 호환 2-튜플 래퍼 유지
  4) refresh_tft_live --with-ssot-fill — 기본값 미호출(하위 호환) · 연결 순서(sync→ssot→deltas)
  5) refresh_tft_live --with-ssot-fill 실패 시 기존 파일 전체 원복
  6) nextjs-app LoL Match-V5 정적 계약 · 247-A summoner 하위 호환
  7) nexa-shared-data.js sha256 불변(f42837a6…) · docs/267a 토큰
  8) node 있으면 Match-V5 하네스 실행(node 없으면 skip)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
AUTO = ROOT / "scripts" / "auto_refresh.py"
TFT_LIVE = ROOT / "scripts" / "refresh_tft_live.py"
ROUTE = ROOT / "nextjs-app" / "src" / "app" / "api" / "lol" / "summoner" / "route.ts"
LOL_LIB = ROOT / "nextjs-app" / "src" / "lib" / "riot-lol.ts"
MATCH_LIB = ROOT / "nextjs-app" / "src" / "lib" / "riot-lol-matches.ts"
SHARED = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
DOC = ROOT / "docs" / "267a-automation-and-lol-match-v5.md"
NODE_HARNESS = ROOT / "tests" / "267a" / "lol_matches_node_test.mjs"
NEXA_SHARED_SHA = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"
KST = timezone(timedelta(hours=9))


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# 1) auto_refresh D-3 사전 예고
# --------------------------------------------------------------------------- #
def test_hub_updated_d3_pre_notice_is_info_and_non_blocking():
    mod = _load(AUTO, "auto_refresh_267a_d3")
    now = datetime(2027, 1, 2, 12, 0, tzinfo=KST)
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "apps.json"
        path.write_text(json.dumps({"apps": {
            "sts2": {"updated": "2026-12-15"},       # 18일 → D-3 info
            "pre19": {"updated": "2026-12-14"},      # 19일 → info
            "pre20": {"updated": "2026-12-13"},      # 20일 → info
            "warnhub": {"updated": "2026-12-10"},    # 23일 → warn
            "okhub": {"updated": "2026-12-16"},      # 17일 → 예고 전
            "fresh": {"updated": "2027-01-01"},
        }}), encoding="utf-8")
        warns = mod.hub_updated_warnings(now, path)
    by_key = {w["key"]: w for w in warns}
    assert "hub-updated-pre:sts2:2026-12-15" in by_key
    sts2 = by_key["hub-updated-pre:sts2:2026-12-15"]
    assert sts2["level"] == "info" and sts2["category"] == "hub-updated-pre"
    assert "18일 경과" in sts2["message"] and "D-3" in sts2["message"]
    assert "CI 비차단" in sts2["message"]
    assert by_key["hub-updated-pre:pre19:2026-12-14"]["level"] == "info"
    assert by_key["hub-updated-pre:pre20:2026-12-13"]["level"] == "info"
    assert by_key["hub-updated:warnhub:2026-12-10"]["level"] == "warn"
    assert not any(k.endswith(":okhub:2026-12-16") or k.endswith(":fresh:2027-01-01")
                   for k in by_key)
    # info 만 있으면 검토 필요 아님 — CI 비차단
    infos = [w for w in warns if w["level"] == "info"]
    assert infos and mod.needs_review(infos, []) is False
    assert mod.needs_review([by_key["hub-updated:warnhub:2026-12-10"]], []) is True
    # D-3 도 CATEGORY_LABELS 에 표기
    assert mod.CATEGORY_LABELS.get("hub-updated-pre")
    # summary_counts 는 info 를 경고 건수에 넣지 않는다
    counts = mod.summary_counts([], warns, [])
    assert counts["warnings"] == 1 and counts["urgent"] == 0


# --------------------------------------------------------------------------- #
# 2) updated 갱신 후보 (공식 뉴스 있음 · 패치 변동 없음)
# --------------------------------------------------------------------------- #
def test_patch_scan_renewal_candidates_from_fixture():
    mod = _load(AUTO, "auto_refresh_267a_cand")
    labels = mod.current_labels()
    notes, actionable, candidates = mod.patch_scan_detailed(
        labels, ROOT / "tests" / "048" / "fixtures")
    assert [a["key"] for a in actionable] == ["patch:lol:26.25"]
    slugs = {c["slug"] for c in candidates}
    assert "sts2" in slugs, candidates
    # ARC 는 현재 라벨이 이미 2.12.0 이라 2.11.0 뉴스는 새 패치가 아니다 → 후보
    assert "arc-raiders" in slugs, candidates
    for c in candidates:
        assert c["level"] == "info" and c["category"] == "updated-candidate"
        assert "data/apps.json" in c["message"] and "updated" in c["message"]
        assert c["key"].startswith("updated-candidate:")
    # 후보는 조치 필요가 아니라 NEEDS_REVIEW 를 켜지 않는다
    assert mod.needs_review([], []) is False
    # 기존 2-튜플 래퍼 하위 호환
    notes2, actionable2 = mod.patch_detections_detailed(
        labels, ROOT / "tests" / "048" / "fixtures")
    assert actionable2 == actionable and notes2 == notes


# --------------------------------------------------------------------------- #
# 3) CLI JSON — renewal_candidates 포함
# --------------------------------------------------------------------------- #
def test_cli_json_includes_renewal_candidates():
    with tempfile.TemporaryDirectory() as td:
        jout = Path(td) / "auto.json"
        r = subprocess.run(
            [sys.executable, str(AUTO), "--dry-run",
             "--fixture-dir", str(ROOT / "tests" / "048" / "fixtures"),
             "--now", "2026-12-20T09:00", "--json-out", str(jout)],
            capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        data = json.loads(jout.read_text(encoding="utf-8"))
    assert "renewal_candidates" in data
    assert any(c["slug"] == "sts2" for c in data["renewal_candidates"])
    # 기존 키 유지(하위 호환)
    for key in ("changed", "moved", "needs_review", "urgent", "summary",
                "fingerprint", "warnings", "actionable", "detections"):
        assert key in data, key


# --------------------------------------------------------------------------- #
# 4·5) refresh_tft_live --with-ssot-fill
# --------------------------------------------------------------------------- #
def _tft_fixture(tmp: Path, mod):
    """refresh_tft_live 모듈 전역 경로를 tmp 사본으로 바꾸고 원복 정보를 돌려준다."""
    meta = tmp / "meta.json"
    deltas = tmp / "meta-deltas.json"
    live = tmp / "tft-live-meta.json"
    fill = tmp / "fill.json"
    grades = tmp / "grades.json"
    snaps = tmp / "snapshots"
    shutil.copy2(ROOT / "data" / "tft" / "meta.json", meta)
    shutil.copy2(ROOT / "data" / "generated" / "meta-deltas.json", deltas)
    shutil.copy2(ROOT / "data" / "generated" / "tft-live-meta.json", live)
    shutil.copy2(ROOT / "data" / "tft" / "sources" / "tftanalytics_fill_TFTSet19.json", fill)
    shutil.copy2(ROOT / "data" / "tft" / "sources" / "cdragon_tft_augment_grades_ko_kr.json", grades)
    saved = (mod.META_PATH, mod.DELTAS_PATH, mod.LIVE_PATH, mod.SNAPSHOT_DIR,
             mod.SSOT_FILL_PATH, mod.SSOT_GRADES_PATH)
    mod.META_PATH, mod.DELTAS_PATH, mod.LIVE_PATH = meta, deltas, live
    mod.SNAPSHOT_DIR = snaps
    mod.SSOT_FILL_PATH, mod.SSOT_GRADES_PATH = fill, grades
    return saved, meta, deltas, live, fill, grades, snaps


def _restore(mod, saved):
    (mod.META_PATH, mod.DELTAS_PATH, mod.LIVE_PATH, mod.SNAPSHOT_DIR,
     mod.SSOT_FILL_PATH, mod.SSOT_GRADES_PATH) = saved


class _FakeRun:
    def __init__(self, *, ssot_rc: int = 0, corrupt_on_ssot: bool = False):
        self.cmds: list[list[str]] = []
        self.ssot_rc = ssot_rc
        self.corrupt_on_ssot = corrupt_on_ssot
        self.mod = None

    def __call__(self, cmd: list[str], cwd=None):
        self.cmds.append(list(cmd))
        joined = " ".join(cmd)
        if "refresh_tft_ssot_fill.py" in joined:
            if self.corrupt_on_ssot and self.mod is not None:
                self.mod.SSOT_FILL_PATH.write_bytes(b"CORRUPT-FILL")
                self.mod.META_PATH.write_bytes(b"CORRUPT-META")
            out = (json.dumps({"mode": "offline", "ok": self.ssot_rc == 0,
                               "changed_files": ["data/tft/meta.json"] if self.ssot_rc == 0 else [],
                               "meta_light_bytes": 48293, "problems": [] if self.ssot_rc == 0 else ["boom"]})
                   if self.ssot_rc == 0 else '{"ok": false, "problems": ["boom"]}')
            return subprocess.CompletedProcess(cmd, self.ssot_rc, out, "")
        if "sync_tft_meta.py" in joined:
            return subprocess.CompletedProcess(
                cmd, 0, json.dumps({"patch_version": "19.2b", "decks": 11,
                                    "opgg_comps": 10, "opgg_analyzed_boards": 12}), "")
        if "compute_meta_deltas.py" in joined:
            return subprocess.CompletedProcess(cmd, 0, "", "")
        raise AssertionError(f"예상 밖 명령: {cmd}")


def test_with_ssot_fill_default_is_backward_compatible():
    mod = _load(TFT_LIVE, "refresh_tft_live_267a_default")
    with tempfile.TemporaryDirectory() as td:
        saved, meta, deltas, live, fill, grades, snaps = _tft_fixture(Path(td), mod)
        try:
            run = _FakeRun()
            out = mod.refresh(offline=True, now=datetime(2027, 1, 2, 12, 0, tzinfo=KST), run=run)
        finally:
            _restore(mod, saved)
    assert out["ok"] is True
    assert not any("refresh_tft_ssot_fill.py" in " ".join(c) for c in run.cmds)
    assert "ssot_fill" not in out
    assert len(run.cmds) == 2  # sync → deltas (기존과 동일)


def test_with_ssot_fill_chains_sync_then_ssot_then_deltas():
    mod = _load(TFT_LIVE, "refresh_tft_live_267a_chain")
    with tempfile.TemporaryDirectory() as td:
        saved, meta, deltas, live, fill, grades, snaps = _tft_fixture(Path(td), mod)
        try:
            run = _FakeRun()
            out = mod.refresh(offline=True, with_ssot_fill=True,
                              now=datetime(2027, 1, 2, 12, 0, tzinfo=KST), run=run)
        finally:
            _restore(mod, saved)
    joined = [" ".join(c) for c in run.cmds]
    idx_sync = next(i for i, c in enumerate(joined) if "sync_tft_meta.py" in c)
    idx_ssot = next(i for i, c in enumerate(joined) if "refresh_tft_ssot_fill.py" in c)
    idx_deltas = next(i for i, c in enumerate(joined) if "compute_meta_deltas.py" in c)
    assert idx_sync < idx_ssot < idx_deltas
    assert "--offline" in run.cmds[idx_ssot] and "--json" in run.cmds[idx_ssot]
    assert out["ok"] is True
    assert out["ssot_fill"]["ok"] is True
    assert out["ssot_fill"]["mode"] == "offline"
    assert out["ssot_fill"]["meta_light_bytes"] == 48293
    assert any("ssot-fill: ok" in n for n in out["notes"])


def test_with_ssot_fill_failure_restores_all_files():
    mod = _load(TFT_LIVE, "refresh_tft_live_267a_fail")
    with tempfile.TemporaryDirectory() as td:
        saved, meta, deltas, live, fill, grades, snaps = _tft_fixture(Path(td), mod)
        before = {p: p.read_bytes() for p in (meta, deltas, live, fill, grades)}
        try:
            run = _FakeRun(ssot_rc=1, corrupt_on_ssot=True)
            run.mod = mod
            raised = False
            try:
                mod.refresh(offline=True, with_ssot_fill=True,
                            now=datetime(2027, 1, 2, 12, 0, tzinfo=KST), run=run)
            except mod.RefreshError as exc:
                raised = True
                assert "refresh_tft_ssot_fill 실패" in str(exc)
        finally:
            _restore(mod, saved)
        assert raised
        for p, raw in before.items():
            assert p.read_bytes() == raw, f"실패인데 바뀐 파일: {p.name}"
        assert not snaps.exists() or list(snaps.iterdir()) == []


def test_refresh_tft_live_static_contract_tokens():
    src = _read(TFT_LIVE)
    for tok in ("SSOT_SCRIPT", "SSOT_FILL_PATH", "SSOT_GRADES_PATH",
                "with_ssot_fill: bool = False", "--with-ssot-fill",
                "refresh_tft_ssot_fill 실패"):
        assert tok in src, tok


# --------------------------------------------------------------------------- #
# 6) nextjs-app LoL Match-V5 정적 계약
# --------------------------------------------------------------------------- #
def test_lol_match_v5_static_contract_and_backward_compat():
    route = _read(ROUTE)
    assert '@/lib/riot-lol-matches' in route
    assert "getLolSummonerWithMatches({ id, region, env: process.env })" in route
    # 247-A 라우트 토큰 보존
    for tok in ("export const runtime = \"nodejs\"", "export const dynamic = \"force-dynamic\"",
                "method_not_allowed", "GET, OPTIONS", "X-LoL-Summoner-Status",
                "X-LoL-Summoner-Configured", "not-configured", "cache-hit"):
        assert tok in route, tok
    assert "console." not in route

    ml = _read(MATCH_LIB)
    for tok in ("lol/match/v5/matches/by-puuid/", "/lol/match/v5/matches/",
                "LOL_MATCH_V5_MIN_COUNT = 5", "LOL_MATCH_V5_MAX_COUNT = 10",
                "LOL_MATCH_V5_DEFAULT_COUNT = 10", "configured: false",
                "riot_api_key_missing", "getLolSummonerWithMatches",
                "match_status", "main_champion", "agg", "kda"):
        assert tok in ml, tok
    assert "console." not in ml
    # 키 미설정은 configured:false 정직 폴백 · 가짜 전적 0건
    assert "matches: []" in ml and "summary: null" in ml
    # Match-V5 조회 실패가 소환사 응답을 깨지 않는다
    assert "Match-V5 조회 실패" in ml

    lib = _read(LOL_LIB)
    # 247-A LolSummonerPayload 계약은 그대로 (matches·puuid 필드 없음)
    block = lib.split("export interface LolSummonerPayload")[1].split("}")[0]
    assert "matches" not in block and "puuid" not in block.lower()
    assert "export async function riotGetJson" in lib


# --------------------------------------------------------------------------- #
# 7) shared data sha256 불변 · 문서 토큰
# --------------------------------------------------------------------------- #
def test_shared_data_sha256_unchanged_and_docs_tokens():
    assert hashlib.sha256(SHARED.read_bytes()).hexdigest() == NEXA_SHARED_SHA
    doc = _read(DOC)
    for tok in ("267-A", "auto_refresh.py", "D-3", "updated 갱신 후보",
                "--with-ssot-fill", "refresh_tft_ssot_fill.py",
                "Match-V5", "lol/match/v5/matches", "configured:false",
                "tests/267a", "하위 호환", "f42837a6"):
        assert tok in doc, tok


# --------------------------------------------------------------------------- #
# 8) node 있으면 Match-V5 하네스 실행
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(not shutil.which("node"), reason="node 없음 — Match-V5 Node 하네스 생략")
def test_lol_match_v5_node_harness():
    proc = subprocess.run(
        ["node", "--experimental-strip-types", "--no-warnings", str(NODE_HARNESS)],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "8 passed" in proc.stdout


def main() -> int:
    tests = [
        test_hub_updated_d3_pre_notice_is_info_and_non_blocking,
        test_patch_scan_renewal_candidates_from_fixture,
        test_cli_json_includes_renewal_candidates,
        test_with_ssot_fill_default_is_backward_compatible,
        test_with_ssot_fill_chains_sync_then_ssot_then_deltas,
        test_with_ssot_fill_failure_restores_all_files,
        test_refresh_tft_live_static_contract_tokens,
        test_lol_match_v5_static_contract_and_backward_compat,
        test_shared_data_sha256_unchanged_and_docs_tokens,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__} {exc}")
    if shutil.which("node"):
        try:
            test_lol_match_v5_node_harness()
            print("PASS test_lol_match_v5_node_harness")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL test_lol_match_v5_node_harness {exc}")
    else:
        print("SKIP test_lol_match_v5_node_harness (node 없음)")
    total = len(tests) + 1
    print(f"\n{total - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
