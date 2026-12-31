"""253-A: 자정 10M1NTRNR 만료 원샷 런북 · check_build 오버레이 번들 가드.

    python3 -m pytest tests/253a -q

1) 런북 `docs/253a-midnight-10m1ntrnr-runbook.md` 필수 사실(시각·sha256·명령·롤백·주의).
2) SSOT `site/static/js/nexa-shared-data.js` 무수정(패치 미적용 상태) · 패치 파일 무변경 · 임시 사본 시뮬레이션.
3) `scripts/check_build.py` 의 `build_overlay_bundle.py --check` 편입(소스 배선 + 동작: stale 번들 검출).
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNBOOK = ROOT / "docs/253a-midnight-10m1ntrnr-runbook.md"
SSOT = ROOT / "site/static/js/nexa-shared-data.js"
PATCH = ROOT / "data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff"
CHECK_BUILD = ROOT / "scripts/check_build.py"
OVERLAY_BUILDER = ROOT / "scripts/build_overlay_bundle.py"
AUDIT = ROOT / "scripts/coupon_audit.py"

SSOT_SHA_196A = "eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b"
PATCH_SHA = "e3a998f973c7e73415c2a24f9d6723039394a524999525e6df40dbed27e8299a"
SSOT_SHA_AFTER = "2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f"
# 261-A(2027-01-01 재점검): SSOT 갱신(TSARITSA·HAPPYNEWYEAR 추가 · QYJW 5종 만료 이동).
SSOT_SHA_261A = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"

OVERLAY_INPUTS = (
    "scripts/build_overlay_bundle.py",
    "data/tft/meta.json",
    "site/extra/tft/index.html",
    "site/extra/lol/index.html",
    "data/game-data/silver-palace/meta.json",
    "data/game-data/silver-palace/missions.json",
    "data/game-data/silver-palace/characters.json",
    "data/game-data/silver-palace/bosses.json",
    "data/game-data/silver-palace/facts.json",
    "data/generated/meta-deltas.json",
    "data/lol/daily-honey-champs.json",
    "overlay-app/api/generated/tft.json",
    "overlay-app/api/generated/lol.json",
    "overlay-app/api/generated/silver-palace.json",
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_check_build():
    scripts = str(ROOT / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import check_build  # noqa: E402
    return check_build


# --------------------------------------------------------------------------- 1) 런북
def test_runbook_has_required_facts_and_commands():
    text = RUNBOOK.read_text(encoding="utf-8")
    for needle in (
        "2027-01-01 00:00 KST",
        "2026-12-31 23:59:59 KST",
        "site/static/js/nexa-shared-data.js",
        "data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff",
        SSOT_SHA_196A,
        PATCH_SHA,
        SSOT_SHA_AFTER,
        "git apply --check",
        "git apply data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff",
        '--as-of "2027-01-01 00:00" --strict',
        "R3 pokemon:10M1NTRNR",
        "38 / 39",
        "error 0",
        "python3 scripts/build.py --clean",
        "python3 scripts/check_build.py",
        "python3 tests/run_js_tests.py",
        "gh pr create",
        "gh pr merge",
        "curl -s https://tierq.pages.dev/assets/js/nexa-shared-data.js",
        "git apply -R data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff",
        "git checkout -- site/static/js/nexa-shared-data.js",
        "git revert -m 1",
        "조기 적용 금지",
    ):
        assert needle in text, needle
    # 자정 가드(지금 시각 < 2027-01-01 00:00 KST → exit 1)가 문서에 있다.
    assert "STOP — 2027-01-01 00:00 KST 전에는 적용 금지" in text


# --------------------------------------------------------------------------- 2) SSOT·패치 무수정 + 시뮬레이션
def test_ssot_untouched_and_patch_not_applied():
    # 254-A 이중 상태: 만료 전 196-A 적용본(ACTIVE reported) / 205-A 전환 후(EXPIRED dead).
    sha = _sha(SSOT)
    assert sha in (SSOT_SHA_196A, SSOT_SHA_AFTER, SSOT_SHA_261A)
    assert _sha(PATCH) == PATCH_SHA
    js = SSOT.read_text(encoding="utf-8")
    active = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
    expired = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
    if sha == SSOT_SHA_196A:
        # 253-A 시점: 196-A 적용본 그대로(205-A 미적용) · 10M1NTRNR 은 ACTIVE 의 reported.
        line = [ln for ln in active.splitlines() if '"code": "10M1NTRNR"' in ln]
        assert len(line) == 1 and '"s": "reported"' in line[0]
        assert '"code": "10M1NTRNR"' not in expired
    else:
        # 2027-01-01 00:00 KST 이후: 205-A 전환 적용본 · 10M1NTRNR 은 EXPIRED 의 dead.
        assert '"code": "10M1NTRNR"' not in active
        line = [ln for ln in expired.splitlines() if '"code": "10M1NTRNR"' in ln]
        assert len(line) == 1 and '"s": "dead"' in line[0]
        assert "2027-01-01 00:00 KST 만료 처리" in line[0]


def test_patch_simulation_in_temp_copy(tmp_path):
    # 실제 SSOT 는 건드리지 않고 임시 사본에만 적용해 결과 sha · 감사를 확인한다.
    target = tmp_path / "site/static/js"
    target.mkdir(parents=True)
    copy = target / "nexa-shared-data.js"
    shutil.copyfile(SSOT, copy)

    if _sha(SSOT) == SSOT_SHA_261A:
        # 261-A 이후: 205-A 는 이미 적용 완료된 이력이고, 옛 diff 는 261-A 재점검으로 문맥이 바뀌어 재적용 대상이 아니다.
        # 현재 SSOT 의 상태(10M1NTRNR = EXPIRED dead · 2027-01-01 00:00 KST 만료 처리)만 검증한다.
        assert _sha(copy) == SSOT_SHA_261A
        js = copy.read_text(encoding="utf-8")
        act = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
        exp = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
        assert '"code": "10M1NTRNR"' not in act
        dead_line = [ln for ln in exp.splitlines() if '"code": "10M1NTRNR"' in ln]
        assert len(dead_line) == 1 and '"s": "dead"' in dead_line[0] and "2027-01-01 00:00 KST 만료 처리" in dead_line[0]
    elif _sha(SSOT) == SSOT_SHA_196A:
        chk = subprocess.run(["git", "apply", "--check", str(PATCH)], cwd=tmp_path, capture_output=True, text=True)
        assert chk.returncode == 0, chk.stderr
        ap = subprocess.run(["git", "apply", str(PATCH)], cwd=tmp_path, capture_output=True, text=True)
        assert ap.returncode == 0, ap.stderr
    else:
        # 254-A 이중 상태: 이미 205-A 적용본이면 역적용으로 만료 전(eb063335) 복원 확인 후 다시 적용한다.
        rev = subprocess.run(["git", "apply", "--reverse", str(PATCH)], cwd=tmp_path, capture_output=True, text=True)
        assert rev.returncode == 0, rev.stderr
        assert _sha(copy) == SSOT_SHA_196A
        ap = subprocess.run(["git", "apply", str(PATCH)], cwd=tmp_path, capture_output=True, text=True)
        assert ap.returncode == 0, ap.stderr
    if _sha(SSOT) != SSOT_SHA_261A:
        assert _sha(copy) == SSOT_SHA_AFTER

    r = subprocess.run(
        [sys.executable, str(AUDIT), "--data", str(copy), "--as-of", "2027-01-01 00:00", "--strict"],
        capture_output=True, text=True, cwd=ROOT,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    expect_counts = "활성 35 / 만료 44" if _sha(SSOT) == SSOT_SHA_261A else "활성 38 / 만료 39"
    assert "error 0" in r.stdout and expect_counts in r.stdout, r.stdout[:300]


# --------------------------------------------------------------------------- 3) check_build 오버레이 번들 가드
def test_check_build_wires_overlay_bundle_check():
    src = CHECK_BUILD.read_text(encoding="utf-8")
    assert "import subprocess" in src
    assert "def check_overlay_bundles() -> None:" in src
    main_body = src.split("def main() -> int:", 1)[1].split("def check_generated_data", 1)[0]
    assert "check_overlay_bundles()" in main_body
    fn_body = src.split("def check_overlay_bundles() -> None:", 1)[1].split("\ndef ", 1)[0]
    assert "build_overlay_bundle.py" in fn_body and '"--check"' in fn_body
    # 읽기 전용 검사 — --check 는 파일을 쓰지 않는다(빌더 소스에서 write_outputs 보다 먼저 반환).
    bsrc = OVERLAY_BUILDER.read_text(encoding="utf-8")
    check_block = bsrc.split("if args.check:", 1)[1].split("write_outputs(outputs, args.out_dir)", 1)[0]
    assert "return 0 if not problems else 1" in check_block


def test_check_build_overlay_guard_detects_stale_bundle(tmp_path, monkeypatch):
    cb = _load_check_build()
    for rel in OVERLAY_INPUTS:
        src = ROOT / rel
        if not src.exists():
            continue
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

    builder = tmp_path / "scripts/build_overlay_bundle.py"
    ok = subprocess.run([sys.executable, str(builder), "--check"], cwd=tmp_path, capture_output=True, text=True)
    assert ok.returncode == 0, ok.stderr

    # 번들이 stale 이면 check_overlay_bundles 가 errors 에 253-A 오류를 기록한다.
    tft = tmp_path / "overlay-app/api/generated/tft.json"
    tft.write_bytes(tft.read_bytes() + b" ")
    monkeypatch.setattr(cb, "ROOT", tmp_path)
    monkeypatch.setattr(cb, "errors", [])
    cb.check_overlay_bundles()
    assert any("253-A" in e and "오버레이 번들" in e and "재생성" in e for e in cb.errors), cb.errors

    # 최신으로 되돌리면 오류 0.
    shutil.copyfile(ROOT / "overlay-app/api/generated/tft.json", tft)
    monkeypatch.setattr(cb, "errors", [])
    cb.check_overlay_bundles()
    assert cb.errors == []


def test_committed_overlay_bundles_are_up_to_date():
    r = subprocess.run([sys.executable, str(OVERLAY_BUILDER), "--check"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
