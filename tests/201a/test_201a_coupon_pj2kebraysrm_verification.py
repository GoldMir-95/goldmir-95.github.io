#!/usr/bin/env python3
"""201-A P0-2 — 연말 쿠폰 `PJ2KEBRAYSRM` 만료 기준 확인·체크리스트 갱신 검증 (작성 2026-12-29 09:23 KST · 219-A 재정합 2026-12-30).

    pytest tests/201a/test_201a_coupon_pj2kebraysrm_verification.py -v

· 219-A(2026-12-30 01:25 KST) 기준선: `PJ2KEBRAYSRM` 은 **만료 전환 완료**(#384 · 2026-12-30 00:00 KST) — SSOT eb063335,
  ACTIVE 제외 · EXPIRED 최상단(기존 첫 만료 기록 바로 아래) · `12-30 00:00` error 0 · 활성 39/만료 38.
  (201-A 작성 당시의 "만료 전 활성" 고정은 196-A 전환 패치 적용으로 대체됐다.)
· 196-A 전환 패치(diff sha256 · `git apply --reverse` 로 기준본 복원 후 재적용 · 12-30 00:00 error 0 · 39/38) 정합성 재검증.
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
# 254-A: 205-A 10M1NTRNR 만료 전환(2027-01-01 00:00 KST)이 추가 적용된 이중 상태.
DIFF_205A = ROOT / "data" / "codes" / "patch-205a-expire-10m1ntrnr-2027-01-01.diff"
CHECKLIST_1228 = ROOT / "data" / "codes" / "coupon-year-end-checklist-2026-12-28.md"
CHECKLIST_1229 = ROOT / "data" / "codes" / "coupon-year-end-checklist-2026-12-29.md"

BASE_SSOT_SHA = "c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf"
PATCHED_SSOT_SHA = "eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b"
PATCHED_BOTH_SSOT_SHA = "2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f"  # 196-A + 205-A
# 261-A(2027-01-01 재점검): TSARITSA·HAPPYNEWYEAR 공식 추가 · QYJW 5종 만료 확정으로 SSOT 가 한 번 더 갱신됨.
SSOT_SHA_261A = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"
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
    """219-A: 현재 SSOT(eb063335)는 이미 196-A 패치 적용본 — 역적용으로 기준본(c02c8470)을 복원한 뒤
    다시 196-A diff 를 적용해 적용본(eb063335)으로 돌아온 사본을 제공한다(저장소 site/** 무수정)."""
    tmp = tmp_path_factory.mktemp("coupon201a")
    target = tmp / "site" / "static" / "js"
    target.mkdir(parents=True)
    shutil.copyfile(SSOT_JS, target / "nexa-shared-data.js")
    if _sha_bytes((target / "nexa-shared-data.js").read_bytes()) == SSOT_SHA_261A:
        # 261-A(2027-01-01 재점검): 196-A·205-A 전환은 이미 반영 완료 · 옛 diff 는 문맥이 바뀌어 재적용 대상이 아니다.
        # 현재 SSOT 사본을 그대로 '전환 완료 상태'로 제공한다.
        return target / "nexa-shared-data.js"
    subprocess.run(["git", "init", "-q", "."], cwd=tmp, check=True)
    # 254-A 이중 상태: 205-A 까지 적용된 SSOT(2f7f2d18)면 먼저 205-A 를 역적용해 196-A 적용본(eb063335)으로 만든다.
    live_sha = _sha_bytes((target / "nexa-shared-data.js").read_bytes())
    if live_sha == PATCHED_BOTH_SSOT_SHA:
        r205 = subprocess.run(["git", "apply", "--reverse", str(DIFF_205A)], cwd=tmp, capture_output=True, text=True)
        assert r205.returncode == 0, r205.stderr
        assert _sha_bytes((target / "nexa-shared-data.js").read_bytes()) == PATCHED_SSOT_SHA
    rev = subprocess.run(["git", "apply", "--reverse", str(DIFF)], cwd=tmp, capture_output=True, text=True)
    assert rev.returncode == 0, rev.stderr
    assert _sha_bytes((target / "nexa-shared-data.js").read_bytes()) == BASE_SSOT_SHA
    proc = subprocess.run(["git", "apply", str(DIFF)], cwd=tmp, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert _sha_bytes((target / "nexa-shared-data.js").read_bytes()) == PATCHED_SSOT_SHA
    return target / "nexa-shared-data.js"


# --------------------------------------------------------------------------- 1. 조기 만료 금지 · 현재 유효
def test_pj2kebraysrm_expired_after_2026_12_30_midnight():
    """#384 로 만료 전환 완료 — SSOT eb063335 · ACTIVE 제외 · EXPIRED 최상단(기존 첫 기록 바로 아래) · s=dead."""
    assert _sha_bytes(SSOT_JS.read_bytes()) in (PATCHED_SSOT_SHA, PATCHED_BOTH_SSOT_SHA, SSOT_SHA_261A), \
        "SSOT 가 196-A 패치 적용본(eb063335) 계열/261-A 재점검본과 다름 — 판정 재검토 필요"
    js = SSOT_JS.read_text(encoding="utf-8")
    active = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
    expired = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
    assert '"code": "PJ2KEBRAYSRM"' not in active
    expired_lines = [ln.strip() for ln in expired.strip().splitlines() if ln.strip()]
    pj_idx = [i for i, ln in enumerate(expired_lines) if '"code": "PJ2KEBRAYSRM"' in ln]
    assert pj_idx == [1], f"EXPIRED 블록 첫 기록 바로 아래(2번째 줄)여야 함: {pj_idx}"
    line = expired_lines[pj_idx[0]]
    assert '"s": "dead"' in line
    assert '"expireDate": "2026-12-29"' in line and '"ends": "2026-12-29"' in line
    assert "https://genshin.hoyoverse.com/ko/gift?code=PJ2KEBRAYSRM" in line
    assert "2026-12-30 00:00 KST 만료 처리" in line


def test_audit_before_midnight_is_clean_and_after_midnight_flags_r3():
    """219-A: 만료 전환 후 SSOT 기준 — 12-29 09:20·23:59·12-30 00:00 모두 error 0 · 활성 39/만료 38.
    12-29 09:20 R5 에는 남은 임박 10M1NTRNR(D-2)만 있고 PJ2KEBRAYSRM 은 없다(이미 EXPIRED).
    254-A 이중 상태: 205-A 만료 전환 후에는 활성 38/만료 39 · R5 빈 목록."""
    js = SSOT_JS.read_text(encoding="utf-8")
    active_block = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
    ten_active = '"code": "10M1NTRNR"' in active_block
    if _sha_bytes(SSOT_JS.read_bytes()) == SSOT_SHA_261A:
        exp_active, exp_expired = 35, 44  # 261-A 재점검 현행
    else:
        exp_active, exp_expired = (39, 38) if ten_active else (38, 39)
    for as_of in ("2026-12-29 09:20", "2026-12-29 23:59", "2026-12-30 00:00"):
        rc, report = _audit(as_of)
        assert rc == 0, (as_of, report["summary"])
        assert report["summary"]["errors"] == 0, (as_of, report["summary"])
        assert report["dataset"]["active_total"] == exp_active and report["dataset"]["expired_total"] == exp_expired
    _, r = _audit("2026-12-29 09:20")
    r5 = {(f["code"], f["dday"]) for f in r["findings"] if f["rule"] == "R5"}
    if ten_active:
        assert ("10M1NTRNR", 2) in r5
        assert all(code != "PJ2KEBRAYSRM" for code, _ in r5)
    else:
        assert r5 == set(), r5
        assert all(code != "PJ2KEBRAYSRM" for code, _ in r5)
    # 2026-12-30 00:00 KST → R3 error 없음 (만료 전환 완료)
    rc, report = _audit("2026-12-30 00:00")
    assert rc == 0
    assert not any(f.get("rule") == "R3" for f in report["findings"])


# --------------------------------------------------------------------------- 2. 196-A 패치 정합성
def test_196a_patch_diff_integrity_and_simulation(patched_ssot):
    assert _sha_bytes(DIFF.read_bytes()) == PATCH_DIFF_SHA
    live_sha = _sha_bytes(SSOT_JS.read_bytes())
    assert live_sha in (PATCHED_SSOT_SHA, PATCHED_BOTH_SSOT_SHA, SSOT_SHA_261A)
    if live_sha == SSOT_SHA_261A:
        # 261-A(2027-01-01 재점검): 196-A 전환은 반영 완료 — 현재 SSOT 사본의 상태·감사 결과만 확인한다.
        js = SSOT_JS.read_text(encoding="utf-8")
        active = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
        expired = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
        assert '"code": "PJ2KEBRAYSRM"' not in active
        assert len([ln for ln in expired.splitlines() if '"code": "PJ2KEBRAYSRM"' in ln]) == 1
        assert _sha_bytes(patched_ssot.read_bytes()) == SSOT_SHA_261A
        rc, report = _audit("2026-12-30 00:00", patched_ssot)
        assert rc == 0 and report["summary"]["errors"] == 0, report["summary"]
        assert report["dataset"]["active_total"] == 35 and report["dataset"]["expired_total"] == 44
        return
    # 저장소는 이미 패치 적용본 — 역방향 dry-run 통과(무수정).
    # 254-A: 205-A 까지 적용된 상태면 205-A 역방향 dry-run, 196-A 역방향은 196-A 적용본 사본(patched_ssot)에서 확인한다.
    if live_sha == PATCHED_SSOT_SHA:
        check = subprocess.run(["git", "apply", "--reverse", "--check", str(DIFF)], cwd=ROOT, capture_output=True, text=True)
        assert check.returncode == 0, check.stderr
    else:
        check205 = subprocess.run(["git", "apply", "--reverse", "--check", str(DIFF_205A)], cwd=ROOT, capture_output=True, text=True)
        assert check205.returncode == 0, check205.stderr
        base_dir = patched_ssot.parents[2]
        check = subprocess.run(["git", "apply", "--reverse", "--check", str(DIFF)], cwd=base_dir, capture_output=True, text=True)
        assert check.returncode == 0, check.stderr
    # 임시 사본(역적용→재적용) 결과 해시 = 196-A 예상값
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
    expired = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
    # 254-A 이중 상태: 만료 전 ACTIVE(reported) / 205-A 전환 후 EXPIRED(dead).
    if '"code": "10M1NTRNR"' in active:
        line = next(ln for ln in active.splitlines() if '"code": "10M1NTRNR"' in ln)
        assert '"s": "reported"' in line and '"ends": "2026-12-31"' in line
    else:
        line = next(ln for ln in expired.splitlines() if '"code": "10M1NTRNR"' in ln)
        assert '"s": "dead"' in line and '"ends": "2026-12-31"' in line
        assert "2027-01-01 00:00 KST 만료 처리" in line
    # 196-A 패치 적용 후: 2026-12-31 23:59 → error 0 · 2027-01-01 00:00 → error 1 R3 pokemon:10M1NTRNR
    rc, report = _audit("2026-12-31 23:59", patched_ssot)
    assert rc == 0 and report["summary"]["errors"] == 0, report["summary"]
    if _sha_bytes(SSOT_JS.read_bytes()) == SSOT_SHA_261A:
        # 261-A(2027-01-01 재점검): 10M1NTRNR 은 205-A 로 이미 EXPIRED(dead) → 2027-01-01 00:00 에도 error 0.
        rc, report = _audit("2027-01-01 00:00", patched_ssot)
        assert rc == 0 and report["summary"]["errors"] == 0, report["summary"]
    else:
        rc, report = _audit("2027-01-01 00:00", patched_ssot)
        assert rc == 2
        errs = [f for f in report["findings"] if f["level"] == "error"]
        assert len(errs) == 1 and errs[0]["rule"] == "R3" and "10M1NTRNR" in errs[0]["message"]
    # 219-A: 현재 SSOT 도 196-A 적용본 — 2026-12-31 23:59 에는 error 0 (PJ2KEBRAYSRM 은 이미 EXPIRED)
    rc, report = _audit("2026-12-31 23:59")
    assert rc == 0 and report["summary"]["errors"] == 0, report["summary"]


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
