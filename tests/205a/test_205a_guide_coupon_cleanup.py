"""205-A — 가이드 만료 쿠폰(`SILVERPALACE1214`) 문구 정정 · `10M1NTRNR` 만료 전환 diff 검증.

    python3 -m pytest tests/205a/ -v

검사 항목
  1. data/guides/silver-palace-*.json 8편 + data/game-data/silver-palace/growth-roadmap-1-30.json 이
     유효한 JSON 이고 `SILVERPALACE1214` 를 계속 언급한다(가이드 8곳 수 유지).
  2. `SILVERPALACE1214` 언급 주변(코드 바로 뒤 70자)에 활성 문구(까지·until·Redeem·입력합니다·可使用至 …)가
     남아 있지 않고, 만료 표기(만료/過期/expired)가 붙어 있다.
  3. auto_refresh._dated_mention(063-C 규칙)이 8편 가이드 모두 True — 만료 후 잔재 경고 없음.
  4. 감사 스냅샷(data/codes/coupon-status-2026-12-28.json)·이전 체크리스트는 무수정 상태로 만료(dead)만 표기.
  5. data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff(+ .md) 존재·sha256·`git apply --check` 통과·
     정확히 1줄 삭제 + 1줄 추가(ACTIVE 의 10M1NTRNR → EXPIRED s=dead, expireDate/ends/reward/src 유지).
  6. 시뮬레이션(임시 사본 · SSOT 무수정 — 205-A 적용 전/후 어느 상태에서도 기준본을 역적용 복원해 동일 검증):
       - 현재 SSOT 그대로 2027-01-01 00:00 → error 2(R3 PJ2KEBRAYSRM + R3 10M1NTRNR · 활성 40/만료 37)
       - 205-A 만 적용 2027-01-01 00:00 → error 1(R3 PJ2KEBRAYSRM 만 남음 · 활성 39/만료 38)
       - 196-A 만 적용 2026-12-30 00:00 → error 0(활성 39/만료 38) · 2027-01-01 00:00 → error 1(R3 10M1NTRNR)
       - 196-A→205-A · 205-A→196-A 두 순서 모두 통과, 같은 sha256 · 2027-01-01 00:00 → error 0 ·
         활성 38/만료 39 · `--strict` exit 0
  7. 패치 안내 문서 필수 사실(기준 커밋·sha256·명령·롤백·한계) 존재.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import auto_refresh as ar  # noqa: E402

SSOT_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
GUIDES_DIR = ROOT / "data" / "guides"
GROWTH_ROADMAP = ROOT / "data" / "game-data" / "silver-palace" / "growth-roadmap-1-30.json"
DIFF_205A = ROOT / "data" / "codes" / "patch-205a-expire-10m1ntrnr-2027-01-01.diff"
DOC_205A = ROOT / "data" / "codes" / "patch-205a-expire-10m1ntrnr-2027-01-01.md"
DIFF_196A = ROOT / "data" / "codes" / "patch-196a-expire-pj2kebraysrm-2026-12-30.diff"
AUDIT = ROOT / "scripts" / "coupon_audit.py"
STATUS_SNAP = ROOT / "data" / "codes" / "coupon-status-2026-12-28.json"
CHECKLIST_1228 = ROOT / "data" / "codes" / "coupon-year-end-checklist-2026-12-28.md"

CODE = "SILVERPALACE1214"
CODE_10M = "10M1NTRNR"
CODE_PJ2 = "PJ2KEBRAYSRM"

BASE_SSOT_SHA = "c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf"
PATCHED_196_ONLY_SHA = "eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b"
PATCHED_205_ONLY_SHA = "34755696e0506909063e48f4bf733af371463108429f82458fd5bb97f5e2dfad"
PATCHED_BOTH_SHA = "2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f"
DIFF_205A_SHA = "e3a998f973c7e73415c2a24f9d6723039394a524999525e6df40dbed27e8299a"
DIFF_196A_SHA = "1d1f6e96fe8e5ad0abc72b2fc956c410e53449bc15ba81ffd79c040dd3be78cb"
# 261-A(2027-01-01 재점검): SSOT 갱신(TSARITSA·HAPPYNEWYEAR 추가 · QYJW 5종 만료 이동) — 옛 diff 는 문맥이 바뀌어 재적용 대상이 아니다.
SSOT_SHA_261A = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"

# 코드 바로 뒤 70자 안에 남아 있으면 "아직 활성"으로 읽히는 문구
ACTIVE_AFTER_CODE = re.compile(
    "|".join([
        r"까지",
        r"\buntil\b",
        r"\bUntil\b",
        r"\bruns until\b",
        r"\bworks until\b",
        r"\bruns to\b",
        r"\bcloses\b",
        r"可使用至",
        r"至\s*(?:2026|12-22|\d)",
        r"\bRedeem\b",
        r"\bEnter the coupon\b",
        r"입력합니다",
        r"닫히고",
        r"기한 전에",
        r"반드시",
    ])
)
EXPIRED_MARKERS = ("만료", "過期", "expired", "Expired")


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _guide_files() -> list[Path]:
    return sorted(p for p in GUIDES_DIR.glob("silver-palace-*.json") if CODE in p.read_text(encoding="utf-8"))


def _target_files() -> list[Path]:
    return _guide_files() + [GROWTH_ROADMAP]


def _audit(data_path: Path | None, as_of: str, strict: bool = False) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(AUDIT), "--as-of", as_of, "--json"]
    if data_path is not None:
        cmd += ["--data", str(data_path)]
    if strict:
        cmd += ["--strict"]
    return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=120)


def _apply_diff(diff: Path, target_root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "apply", str(diff)], cwd=target_root, capture_output=True, text=True)


def _copy_ssot(root: Path) -> Path:
    dest = root / "site" / "static" / "js" / "nexa-shared-data.js"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SSOT_JS, dest)
    return dest


def _copy_base_ssot(root: Path) -> Path:
    """219-A: 현재 SSOT(196-A 적용본 eb063335)에서 196-A diff 를 역적용해 기준본(c02c8470)을 복원한다.
    2027-01-01 이후 205-A 까지 적용된 상태(2f7f2d18)에서는 205-A 를 먼저 역적용한다 —
    전환 적용 여부와 무관하게 같은 기준본에서 시뮬레이션한다."""
    dest = _copy_ssot(root)
    subprocess.run(["git", "init", "-q", "."], cwd=root, check=True)
    if _sha_bytes(dest.read_bytes()) == PATCHED_BOTH_SHA:
        res = subprocess.run(["git", "apply", "--reverse", str(DIFF_205A)], cwd=root,
                             capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
        assert _sha_bytes(dest.read_bytes()) == PATCHED_196_ONLY_SHA
    res = subprocess.run(["git", "apply", "--reverse", str(DIFF_196A)], cwd=root, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    assert _sha_bytes(dest.read_bytes()) == BASE_SSOT_SHA
    return dest


def _live_ssot_sha() -> str:
    """현재 SSOT 는 196-A 적용본(205-A 전)·양쪽 적용본(205-A 후)·261-A 재점검본 중 하나여야 한다."""
    sha = _sha_bytes(SSOT_JS.read_bytes())
    assert sha in (PATCHED_196_ONLY_SHA, PATCHED_BOTH_SHA, SSOT_SHA_261A), sha
    return sha


def _errors(report: dict) -> list[dict]:
    return [f for f in report["findings"] if f.get("level") == "error"]


# --------------------------------------------------------------------------- 1~3. 가이드 문구 정정
def test_guide_json_files_valid_and_still_mention_code():
    guides = _guide_files()
    assert len(guides) == 8, [p.name for p in guides]
    for p in guides + [GROWTH_ROADMAP]:
        d = json.loads(p.read_text(encoding="utf-8"))
        assert isinstance(d, dict) and d, p.name
        assert CODE in p.read_text(encoding="utf-8"), p.name


def test_no_active_wording_around_expired_coupon():
    for p in _target_files():
        text = p.read_text(encoding="utf-8")
        hits = list(re.finditer(re.escape(CODE), text))
        assert hits, p.name
        for m in hits:
            after = text[m.end():m.end() + 70]
            bad = ACTIVE_AFTER_CODE.search(after)
            assert bad is None, f"{p.name}: 활성 문구 잔존 {bad.group(0)!r} — {after[:120]!r}"
            window = text[max(0, m.start() - 40):m.end() + 90]
            assert any(mark in window for mark in EXPIRED_MARKERS), (
                f"{p.name}: 만료 표기 없음 — {window[:160]!r}"
            )


def test_guide_mentions_stay_expire_dated_for_auto_refresh():
    mentions = ar.code_mentions()
    guides = {p: b for p, b in mentions.items() if p.startswith("data/guides/") and CODE in b}
    assert len(guides) == 8, sorted(guides)
    for p, body in guides.items():
        assert ar._dated_mention(CODE, body, "2026-12-22T00:59"), p


def test_audit_snapshot_and_old_checklist_keep_dead_only():
    snap = json.loads(STATUS_SNAP.read_text(encoding="utf-8"))
    expired = {c.get("code"): c for c in snap.get("expired_codes", [])}
    assert CODE in expired and expired[CODE].get("s") == "dead"
    assert expired[CODE].get("ends") == "2026-12-22T00:59"
    # 활성/D-day 목록에는 이 코드가 없어야 한다
    for bucket in ("dday_active", "expiring_d3", "expiring_d7", "expired_overdue"):
        for row in snap.get(bucket, []):
            code = row.get("code") if isinstance(row, dict) else None
            assert code != CODE, f"{bucket} 에 {CODE} 잔존"
    checklist = CHECKLIST_1228.read_text(encoding="utf-8")
    assert "SILVERPALACE1214" in checklist and "EXPIRED" in checklist


# --------------------------------------------------------------------------- 5. diff 파일 자체
def test_patch_205a_exists_sha_and_clean_apply(tmp_path):
    assert DIFF_205A.exists() and DOC_205A.exists()
    diff_bytes = DIFF_205A.read_bytes()
    assert _sha_bytes(diff_bytes) == DIFF_205A_SHA

    # 205-A 적용 전 상태(196-A 적용본) 기준으로 apply --check (임시 사본에서).
    # 이미 적용된 뒤라면 역적용으로 적용 전 상태를 복원한 뒤 같은 검사를 한다.
    live_sha = _live_ssot_sha()
    if live_sha == SSOT_SHA_261A:
        # 261-A(2027-01-01 재점검): 205-A 전환은 반영 완료 — 현재 SSOT 상태만 확인한다(옛 diff 재적용 대상 아님).
        js = SSOT_JS.read_text(encoding="utf-8")
        active_block = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
        expired_block = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
        assert f'"code": "{CODE_10M}"' not in active_block
        dead_lines = [ln for ln in expired_block.splitlines() if f'"code": "{CODE_10M}"' in ln]
        assert len(dead_lines) == 1 and '"s": "dead"' in dead_lines[0]
    else:
        target = tmp_path / "site" / "static" / "js"
        target.mkdir(parents=True)
        shutil.copyfile(SSOT_JS, target / "nexa-shared-data.js")
        if live_sha == PATCHED_BOTH_SHA:
            rev = subprocess.run(["git", "apply", "--reverse", str(DIFF_205A)], cwd=tmp_path,
                                 capture_output=True, text=True)
            assert rev.returncode == 0, rev.stderr
            assert _sha_bytes((target / "nexa-shared-data.js").read_bytes()) == PATCHED_196_ONLY_SHA
        chk = subprocess.run(["git", "apply", "--check", str(DIFF_205A)], cwd=tmp_path,
                             capture_output=True, text=True)
        assert chk.returncode == 0, chk.stderr

    text = diff_bytes.decode("utf-8")
    minus = [ln for ln in text.splitlines() if ln.startswith("-") and not ln.startswith("---")]
    plus = [ln for ln in text.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    assert len(minus) == 1 and len(plus) == 1
    assert '"code": "10M1NTRNR"' in minus[0] and '"s": "reported"' in minus[0]
    added = plus[0]
    assert '"code": "10M1NTRNR"' in added and '"s": "dead"' in added
    assert '"expireDate": "2026-12-31"' in added and '"ends": "2026-12-31"' in added
    assert '"reward": "퀵 쿠폰 100장"' in added
    assert '"src": "https://www.serebii.net/pokemonchampions/serialcode.shtml"' in added
    assert "2027-01-01 00:00 KST 만료 처리" in added
    assert added.rstrip().endswith("},"), "EXPIRED 목록 중간 삽입은 줄 끝 쉼표가 필요"


# --------------------------------------------------------------------------- 6. 시뮬레이션
def test_simulation_current_ssot_has_one_error_at_2027_01_01(tmp_path):
    """219-A: 현재 SSOT(196-A 적용본 eb063335) → 2027-01-01 00:00 error 1(R3 10M1NTRNR) · 39/38.
    역적용 기준본(c02c8470) → error 2(R3 PJ2KEBRAYSRM + R3 10M1NTRNR) · 40/37.
    205-A 적용 후(2f7f2d18)에는 같은 시각 error 0 · 38/39 여야 한다(날짜 경계 양쪽 상태 모두 검증)."""
    live_sha = _live_ssot_sha()
    r = _audit(None, "2027-01-01 00:00")
    report = json.loads(r.stdout)
    errs = _errors(report)
    if live_sha == SSOT_SHA_261A:
        # 261-A(2027-01-01 재점검) 현행: 10M1NTRNR·PJ2KEBRAYSRM 모두 EXPIRED(dead) → error 0 · 활성 35 / 만료 44.
        assert report["summary"]["errors"] == 0, [f["message"] for f in errs]
        assert report["dataset"]["active_total"] == 35 and report["dataset"]["expired_total"] == 44
        assert _audit(None, "2027-01-01 00:00", strict=True).returncode == 0
        assert _audit(None, "2026-12-29 23:59", strict=True).returncode == 0
        return
    if live_sha == PATCHED_196_ONLY_SHA:
        assert report["summary"]["errors"] == 1, [f["message"] for f in errs]
        assert len(errs) == 1 and errs[0]["rule"] == "R3" and CODE_10M in errs[0]["message"]
        assert report["dataset"]["active_total"] == 39 and report["dataset"]["expired_total"] == 38
        assert _audit(None, "2027-01-01 00:00", strict=True).returncode == 2
    else:
        assert report["summary"]["errors"] == 0, [f["message"] for f in errs]
        assert report["dataset"]["active_total"] == 38 and report["dataset"]["expired_total"] == 39
        assert _audit(None, "2027-01-01 00:00", strict=True).returncode == 0
    # 만료 전(12-29 23:59) 현재 상태는 error 0
    assert _audit(None, "2026-12-29 23:59", strict=True).returncode == 0

    base = _copy_base_ssot(tmp_path / "base")
    report2 = json.loads(_audit(base, "2027-01-01 00:00").stdout)
    errs2 = _errors(report2)
    assert len(errs2) == 2
    msgs = " ".join(f["message"] for f in errs2)
    assert CODE_PJ2 in msgs and CODE_10M in msgs
    assert report2["dataset"]["active_total"] == 40 and report2["dataset"]["expired_total"] == 37
    assert _audit(base, "2027-01-01 00:00", strict=True).returncode == 2


def test_simulation_205a_only_leaves_only_pj2_error(tmp_path):
    if _live_ssot_sha() == SSOT_SHA_261A:
        # 261-A(2027-01-01 재점검) 현행: 205-A 전환 결과(10M1NTRNR EXPIRED dead)가 이미 SSOT 에 반영돼 있다.
        js = SSOT_JS.read_text(encoding="utf-8")
        active_block = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
        expired_block = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
        assert f'"code": "{CODE_10M}"' not in active_block
        dead_lines = [ln for ln in expired_block.splitlines() if f'"code": "{CODE_10M}"' in ln]
        assert len(dead_lines) == 1 and '"s": "dead"' in dead_lines[0]
        report = json.loads(_audit(None, "2027-01-01 00:00").stdout)
        assert report["summary"]["errors"] == 0
        assert report["dataset"]["active_total"] == 35 and report["dataset"]["expired_total"] == 44
        return
    patched = _copy_base_ssot(tmp_path)
    assert _apply_diff(DIFF_205A, tmp_path).returncode == 0
    assert _sha_bytes(patched.read_bytes()) == PATCHED_205_ONLY_SHA

    report = json.loads(_audit(patched, "2027-01-01 00:00").stdout)
    errs = _errors(report)
    assert len(errs) == 1 and errs[0]["rule"] == "R3" and CODE_PJ2 in errs[0]["message"]
    assert not any(CODE_10M in str(f.get("message", "")) for f in errs)
    assert report["dataset"]["active_total"] == 39 and report["dataset"]["expired_total"] == 38
    assert _audit(patched, "2027-01-01 00:00", strict=True).returncode == 2

    js = patched.read_text(encoding="utf-8")
    active_block = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
    expired_block = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
    assert f'"code": "{CODE_10M}"' not in active_block
    dead_lines = [ln for ln in expired_block.splitlines() if f'"code": "{CODE_10M}"' in ln]
    assert len(dead_lines) == 1 and '"s": "dead"' in dead_lines[0]


def test_simulation_196a_and_205a_both_orders_zero_errors(tmp_path):
    assert DIFF_196A.exists() and _sha_bytes(DIFF_196A.read_bytes()) == DIFF_196A_SHA

    if _live_ssot_sha() == SSOT_SHA_261A:
        # 261-A(2027-01-01 재점검) 현행: 196-A·205-A 전환이 모두 반영된 SSOT — 12-30 00:00·12-31 23:59·2027-01-01 00:00 모두 error 0.
        for when in ("2026-12-30 00:00", "2026-12-31 23:59", "2027-01-01 00:00"):
            r1230 = json.loads(_audit(None, when).stdout)
            assert r1230["summary"]["errors"] == 0, when
            assert r1230["dataset"]["active_total"] == 35 and r1230["dataset"]["expired_total"] == 44, when
        assert _audit(None, "2027-01-01 00:00", strict=True).returncode == 0
        return

    for order in ("196a-then-205a", "205a-then-196a"):
        root = tmp_path / order
        patched = _copy_base_ssot(root)
        diffs = [DIFF_196A, DIFF_205A] if order == "196a-then-205a" else [DIFF_205A, DIFF_196A]
        for d in diffs:
            res = _apply_diff(d, root)
            assert res.returncode == 0, f"{order}: {d.name} — {res.stderr}"
        assert _sha_bytes(patched.read_bytes()) == PATCHED_BOTH_SHA, order

        report = json.loads(_audit(patched, "2027-01-01 00:00").stdout)
        assert report["summary"]["errors"] == 0, [f["message"] for f in _errors(report)]
        assert report["dataset"]["active_total"] == 38 and report["dataset"]["expired_total"] == 39
        assert _audit(patched, "2027-01-01 00:00", strict=True).returncode == 0
        # 12-31 23:59 · 12-30 00:00 에서도 error 0
        for when in ("2026-12-30 00:00", "2026-12-31 23:59"):
            r = json.loads(_audit(patched, when).stdout)
            assert r["summary"]["errors"] == 0, when

    # 현재 SSOT 상태별 판정 — 196-A 만: 12-30 00:00 error 0(39/38) · 2027-01-01 error 1(R3 10M1NTRNR)
    # 양쪽 적용 후: 두 시각 모두 error 0(38/39)
    live_sha = _live_ssot_sha()
    r1230 = json.loads(_audit(None, "2026-12-30 00:00").stdout)
    assert r1230["summary"]["errors"] == 0
    r0701 = json.loads(_audit(None, "2027-01-01 00:00").stdout)
    errs = _errors(r0701)
    if live_sha == PATCHED_196_ONLY_SHA:
        assert r1230["dataset"]["active_total"] == 39 and r1230["dataset"]["expired_total"] == 38
        assert len(errs) == 1 and errs[0]["rule"] == "R3" and CODE_10M in errs[0]["message"]
    else:
        assert r1230["dataset"]["active_total"] == 38 and r1230["dataset"]["expired_total"] == 39
        assert errs == [] and r0701["summary"]["errors"] == 0


# --------------------------------------------------------------------------- 7. 문서
def test_205a_doc_has_required_facts():
    text = DOC_205A.read_text(encoding="utf-8")
    for needle in (
        "2027-01-01 00:00 KST",
        "2026-12-31 23:59",
        '--as-of "2027-01-01 00:00" --strict',
        "git apply",
        "site/static/js/nexa-shared-data.js",
        "1521db2c30ba4bc7499f8d7cded5d9c5705265ed",
        BASE_SSOT_SHA,
        PATCHED_BOTH_SHA,
        PATCHED_205_ONLY_SHA,
        DIFF_205A_SHA,
        DIFF_196A_SHA,
        "R3 pokemon:10M1NTRNR",
        "38 / 39",
        "error 0",
        "git checkout -- site/static/js/nexa-shared-data.js",
        "k-code",
        "아직 적용하지 않았습니다",
        "site/**` 무수정",
        "data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff",
        "196-A",
        "AZHG3SKV31LU",
    ):
        assert needle in text, f"패치 문서 누락: {needle!r}"
