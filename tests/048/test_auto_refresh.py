#!/usr/bin/env python3
"""048 auto_refresh 오프라인 테스트. 네트워크 없이 fixture·현행 SSOT 로 검증.

267-A: 261-A 쿠폰 SSOT 갱신으로 노후해진 기대값(옛 실버 코드·고정 만료 개수)을
현행 SSOT 에서 날짜를 유도하는 방식으로 청산하고, pytest 수집이 가능하도록
`main()` + `if __name__ == "__main__":` 래핑으로 정리했다.

    python3 -m pytest tests/048 -q
    python3 tests/048/test_auto_refresh.py
"""
from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import auto_refresh as ar  # noqa: E402

KST = timezone(timedelta(hours=9))

SAMPLE = """(function () {
  var ACTIVE = [
    {"g": "silver", "code": "OLD1", "s": "official", "expireAt": "2026-12-22T00:59", "ends": "2026-12-22T00:59", "note": "n"},
    {"g": "genshin", "code": "DATE1", "s": "official", "expireDate": "2026-12-30", "ends": "2026-12-30", "note": "n"},
    {"g": "wuwa", "code": "KEEP1", "s": "official", "ends": "", "note": "n"}
  ];
  var EXPIRED = [
    {"g": "genshin", "code": "DEAD1", "s": "dead", "ends": "", "note": "n"}
  ];
})();
"""


def _dated_active(real: str) -> list[dict]:
    """현행 SSOT 의 ACTIVE 중 만료일이 있는 항목(날짜 하드코딩 금지)."""
    _, _, active = ar.parse_entries(real.split("\n"), "var ACTIVE = [")
    return [e for e in active if e.get("expireAt") or e.get("expireDate")]


def test_demotion_boundaries():
    # 만료 전: 아무것도 안 움직임
    out, moved = ar.demote_expired_coupons(
        SAMPLE, datetime(2026, 12, 20, 9, 0, tzinfo=KST))
    assert moved == [] and out == SAMPLE

    # expireAt 경과: OLD1만 이동, s=dead, 자동 강등 노트
    out, moved = ar.demote_expired_coupons(
        SAMPLE, datetime(2026, 12, 23, 9, 0, tzinfo=KST))
    assert [e["code"] for e in moved] == ["OLD1"]
    assert moved[0]["s"] == "dead"
    assert "자동 강등" in moved[0]["note"]
    assert '"KEEP1"' in out.split("var EXPIRED")[0]
    assert '"DATE1"' in out.split("var EXPIRED")[0]
    assert out.index('"OLD1"') < out.index('"DEAD1"')

    # 날짜만 있는 만료일: 당일 23:59까지 유효, 다음날 강등
    _, moved = ar.demote_expired_coupons(
        SAMPLE, datetime(2026, 12, 30, 23, 0, tzinfo=KST))
    assert "DATE1" not in [e["code"] for e in moved]
    _, moved = ar.demote_expired_coupons(
        SAMPLE, datetime(2026, 12, 31, 0, 1, tzinfo=KST))
    assert "DATE1" in [e["code"] for e in moved]


def test_real_ssot_future_demotes_dated_codes():
    """현행 SSOT(261-A 이후)의 만료일 있는 ACTIVE 전부가 미래 시점에 강등된다."""
    real = ar.SHARED.read_text(encoding="utf-8")
    _, moved = ar.demote_expired_coupons(
        real, datetime(2026, 12, 20, 15, 0, tzinfo=KST))
    assert moved == []

    dated = _dated_active(real)
    assert dated, "현행 SSOT ACTIVE 에 만료일 있는 코드가 없다 — 픽스처 재점검"
    expiry = [ar._expiry_dt(e) for e in dated]
    assert all(dt is not None for dt in expiry), "만료일 파싱 실패 항목 있음"
    future = max(expiry) + timedelta(days=1)
    out, moved = ar.demote_expired_coupons(real, future)
    assert {e["code"] for e in moved} == {e["code"] for e in dated}
    assert all(e["s"] == "dead" and "자동 강등" in e["note"] for e in moved)
    # 강등 후 ACTIVE 에는 만료일 있는 항목이 남지 않는다
    _, _, active_after = ar.parse_entries(out.split("\n"), "var ACTIVE = [")
    assert not any(e.get("expireAt") or e.get("expireDate")
                   for e in active_after)


def test_patch_detection_fixture():
    # DDragon 16.25 vs 라벨 26.24 → 감지, ARC 2.11 감지,
    # 제3자 9.9 무시, STS2 동일 버전 무감지
    notes = ar.patch_detections(ar.current_labels(),
                                ROOT / "tests" / "048" / "fixtures")
    joined = "\n".join(notes)
    assert "26.25" in joined
    assert "2.11.0" in joined
    assert "9.9" not in joined
    assert "sts2: Steam 뉴스" not in joined


def test_cli_reports_moved_from_current_ssot():
    """CLI --dry-run 이 현행 SSOT 기준 미래 시점에서 이동 코드를 보고한다."""
    real_bytes = ar.SHARED.read_bytes()
    real = real_bytes.decode("utf-8")
    dated = _dated_active(real)
    assert dated
    future = max(ar._expiry_dt(e) for e in dated) + timedelta(days=2)
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "auto_refresh.py"),
         "--dry-run", "--fixture-dir", str(ROOT / "tests" / "048" / "fixtures"),
         "--now", future.strftime("%Y-%m-%dT%H:%M")],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "CHANGED=1" in r.stdout
    for e in dated:
        assert e["code"] in r.stdout, e["code"]
    assert ar.SHARED.read_bytes() == real_bytes, "dry-run 인데 SSOT 가 바뀜"


def main() -> int:
    tests = [
        test_demotion_boundaries,
        test_real_ssot_future_demotes_dated_codes,
        test_patch_detection_fixture,
        test_cli_reports_moved_from_current_ssot,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__} {exc}")
    print(f"\n{len(tests) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
