#!/usr/bin/env python3
"""201-A P0-2 — 연말 쿠폰 `PJ2KEBRAYSRM` 만료 기준 확인·체크리스트 갱신 검증 (2026-12-29 09:23 KST).

    pytest tests/201a/test_201a_coupon_pj2kebraysrm_verification.py -v

· 2026-12-29 09:23 KST 현재 `PJ2KEBRAYSRM` 은 **아직 유효**(날짜만 있는 `ends: 2026-12-29` → 당일 23:59:59 KST까지 활성)
  → 조기 EXPIRED 이동 금지(SSOT ACTIVE 유지 · sha256 무변경)를 실측으로 고정한다.
· 196-A 전환 패치(diff sha256 · `git apply --check` · 임시 사본 적용 후 12-30 00:00 error 0 · 39/38) 정합성 재검증.
· `10M1NTRNR`(2026-12-31 · reported) 메모: 패치 적용 후 2026-12-31 23:59 error 0 · 2027-01-01 00:00 R3 error 1.
· 체크리스트 문서 `data/codes/coupon-year-end-checklist-2026-12-29.md` 필수 사실 토큰.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SSOT_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
AUDIT = ROOT / "scripts" / "coupon_audit.py"
DIFF = ROOT / "data" / "codes" / "patch-196a-expire-pj2kebraysrm-2026-12-30.diff"
PATCH_DOC = ROOT / "data" / "codes" / "patch-196a-expire-pj2kebraysrm-2026-12-30.md"
CHECKLIST_1228 = ROOT / "data" / "codes" / "coupon-year-end-checklist-2026-12-28.md"
CHECKLIST_1229 = ROOT / "data" / "codes" / "coupon-year-end-checklist-2026-12-29.md"

BASE_SSOT_SHA = "c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf"
PATCHED_SSOT_SHA = "eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b"
PATCH_DIFF_SHA = "1d1f6e96fe8e5ad0abc72b2fc956c410e53449bc15ba81ffd79c040dd3be78cb"
BASE_COMMIT = "308c9b5dfe7c60a6a25186f65b6aec64d905e198"


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _audit(as_of: str, data_path: pathlib.Path | None = None, strict: bool = True):
    cmd = [sys.executable, str(AUDIT), "--as-of", as_of, "--json"]
    if data_path is not None:
        cmd += ["--data", str(data_path)]
    if strict:
        cmd += ["--strict"]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=120)
    report = json.loads(proc.stdout)
    return proc.returncode, report


@pytest.fixture(scope="module")
def patched_ssot(tmp_path_factory) -> pathlib.Path:
    tmp = tmp_path_factory.mktemp("coupon201a")
    target = tmp / "site" / "static" / "js"
    target.mkdir(parents=True)
    shutil.copyfile(SSOT_JS, target / "nexa-shared-data.js")
    subprocess.run(["git", "init", "-q", "."], cwd=tmp, check=True)
    proc = subprocess.run(["git", "apply", str(DIFF)], cwd=tmp, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return target / "nexa-shared-data.js"


# --------------------------------------------------------------------------- 1. 조기 만료 금지 · 현재 유효
def test_pj2kebraysrm_is_still_active_and_must_not_be_expired_early():
    assert _sha_bytes(SSOT_JS.read_bytes()) == BASE_SSOT_SHA, "SSOT 변경됨 — 201-A 판정 재검토 필요"
    js = SSOT_JS.read_text(encoding="utf-8")
    active = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
    expired = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
    assert '"code": "PJ2KEBRAYSRM"' in active
    assert '"code": "PJ2KEBRAYSRM"' not in expired
    line = next(ln for ln in active.splitlines() if '"code": "PJ2KEBRAYSRM"' in ln)
    assert '"s": "official"' in line
    assert '"expireDate": "2026-12-29"' in line and '"ends": "2026-12-29"' in line
    assert "https://genshin.hoyoverse.com/ko/gift?code=PJ2KEBRAYSRM" in line


def test_audit_before_midnight_is_clean_and_after_midnight_flags_r3():
    # 2026-12-29 09:20 KST · 23:59 KST → error 0 (아직 유효)
    for as_of in ("2026-12-29 09:20", "2026-12-29 23:59"):
        rc, report = _audit(as_of)
        assert rc == 0, (as_of, report["summary"])
        assert report["summary"]["errors"] == 0, (as_of, report["summary"])
        assert report["dataset"]["active_total"] == 40 and report["dataset"]["expired_total"] == 37
    # 09:20: D-0 R5 PJ2KEBRAYSRM · D-2 R5 10M1NTRNR (warn)
    _, r = _audit("2026-12-29 09:20")
    r5 = {(f["code"], f["dday"]) for f in r["findings"] if f["rule"] == "R5"}
    assert ("PJ2KEBRAYSRM", 0) in r5 and ("10M1NTRNR", 2) in r5
    # 2026-12-30 00:00 KST → 패치 전 error 1 R3 PJ2KEBRAYSRM (exit 2)
    rc, report = _audit("2026-12-30 00:00")
    assert rc == 2
    errs = [f for f in report["findings"] if f["level"] == "error"]
    assert len(errs) == 1 and errs[0]["rule"] == "R3" and "PJ2KEBRAYSRM" in errs[0]["message"]


# --------------------------------------------------------------------------- 2. 196-A 패치 정합성
def test_196a_patch_diff_integrity_and_simulation(patched_ssot):
    assert _sha_bytes(DIFF.read_bytes()) == PATCH_DIFF_SHA
    assert _sha_bytes(SSOT_JS.read_bytes()) == BASE_SSOT_SHA
    # 저장소 무수정 상태에서 dry-run 통과
    check = subprocess.run(["git", "apply", "--check", str(DIFF)], cwd=ROOT, capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    # 임시 사본 적용 결과 해시 = 196-A 예상값
    assert _sha_bytes(patched_ssot.read_bytes()) == PATCHED_SSOT_SHA
    # 패치 후 2026-12-30 00:00 → error 0 · 활성 39 / 만료 38 · strict exit 0
    rc, report = _audit("2026-12-30 00:00", patched_ssot)
    assert rc == 0 and report["summary"]["errors"] == 0, report["summary"]
    assert report["dataset"]["active_total"] == 39 and report["dataset"]["expired_total"] == 38


def test_patch_doc_addendum_and_no_regression(patched_ssot):
    doc = PATCH_DOC.read_text(encoding="utf-8")
    assert "2026-12-29 09:23 KST 201-A 재검증" in doc
    assert "아직 적용하지 않았습니다" in doc
    # 패치 전후 감사 결과가 기존 196-A 문서 서술과 같은지(12-29 23:59 error 0 · 12-30 error 0)
    rc, _ = _audit("2026-12-29 23:59", patched_ssot)
    assert rc == 0
    rc, _ = _audit("2026-12-30 00:00", patched_ssot)
    assert rc == 0


# --------------------------------------------------------------------------- 3. 10M1NTRNR 메모
def test_10m1ntrnr_memo_and_next_year_simulation(patched_ssot):
    js = SSOT_JS.read_text(encoding="utf-8")
    active = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
    line = next(ln for ln in active.splitlines() if '"code": "10M1NTRNR"' in ln)
    assert '"s": "reported"' in line and '"ends": "2026-12-31"' in line
    # 196-A 패치 적용 후: 2026-12-31 23:59 → error 0 · 2027-01-01 00:00 → error 1 R3 pokemon:10M1NTRNR
    rc, report = _audit("2026-12-31 23:59", patched_ssot)
    assert rc == 0 and report["summary"]["errors"] == 0, report["summary"]
    rc, report = _audit("2027-01-01 00:00", patched_ssot)
    assert rc == 2
    errs = [f for f in report["findings"] if f["level"] == "error"]
    assert len(errs) == 1 and errs[0]["rule"] == "R3" and "10M1NTRNR" in errs[0]["message"]
    # 패치 전에는 2026-12-31 23:59 에도 PJ2KEBRAYSRM R3 error 1
    rc, report = _audit("2026-12-31 23:59")
    assert rc == 2 and report["summary"]["errors"] == 1


# --------------------------------------------------------------------------- 4. 체크리스트 문서
def test_checklist_2026_12_29_required_facts():
    assert CHECKLIST_1229.is_file()
    text = CHECKLIST_1229.read_text(encoding="utf-8")
    for needle in (
        "201-A",
        "2026-12-29 09:23 KST",
        BASE_COMMIT,
        BASE_SSOT_SHA,
        PATCHED_SSOT_SHA,
        PATCH_DIFF_SHA,
        "PJ2KEBRAYSRM",
        "10M1NTRNR",
        "아직 유효",
        "EXPIRED` 로 옮기지 않았습니다",
        "2026-12-29 23:59:59 KST",
        "2026-12-30 00:00 KST 이후",
        "2026-12-31 23:59:59 KST",
        "2027-01-01 00:00 KST 이후",
        "https://genshin.hoyoverse.com/ko/gift?code=PJ2KEBRAYSRM",
        "git apply --check",
        "git apply data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff",
        "R3 genshin:PJ2KEBRAYSRM",
        "R3 pokemon:10M1NTRNR",
        "39 / 38",
        "error 0",
        "40 / 37",
        "site/**` 무수정",
    ):
        assert needle in text, f"체크리스트 누락: {needle!r}"
    assert re.search(r"password\s*=|-----BEGIN|eyJ[a-zA-Z0-9_-]{20,}|sk-[A-Za-z0-9]{16,}", text) is None
    # 기존 12-28 체크리스트(기록)는 그대로 보존
    assert CHECKLIST_1228.is_file() and "2026-12-28 18:10 KST" in CHECKLIST_1228.read_text(encoding="utf-8")
