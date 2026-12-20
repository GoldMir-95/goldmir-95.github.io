#!/usr/bin/env python3
"""048 auto_refresh 오프라인 테스트. 네트워크 없이 fixture로 검증."""
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import auto_refresh as ar  # noqa: E402

KST = timezone(timedelta(hours=9))
passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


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

# 만료 전: 아무것도 안 움직임
out, moved = ar.demote_expired_coupons(
    SAMPLE, datetime(2026, 12, 20, 9, 0, tzinfo=KST))
check("before expiry no move", moved == [] and out == SAMPLE)

# expireAt 경과: OLD1만 이동, s=dead, 자동 강등 노트
out, moved = ar.demote_expired_coupons(
    SAMPLE, datetime(2026, 12, 23, 9, 0, tzinfo=KST))
check("expireAt moved", [e["code"] for e in moved] == ["OLD1"])
check("moved s=dead", moved[0]["s"] == "dead")
check("moved note", "자동 강등" in moved[0]["note"])
check("active keeps others", '"KEEP1"' in out.split("var EXPIRED")[0]
      and '"DATE1"' in out.split("var EXPIRED")[0])
check("expired has OLD1 first", out.index('"OLD1"') < out.index('"DEAD1"'))

# 날짜만 있는 만료일: 당일 23:59까지 유효, 다음날 강등
_, moved = ar.demote_expired_coupons(
    SAMPLE, datetime(2026, 12, 30, 23, 0, tzinfo=KST))
check("expireDate same day kept", "DATE1" not in [e["code"] for e in moved])
_, moved = ar.demote_expired_coupons(
    SAMPLE, datetime(2026, 12, 31, 0, 1, tzinfo=KST))
check("expireDate next day moved", "DATE1" in [e["code"] for e in moved])

# 실제 데이터 파일 파싱 가능 + 현재 시점 강등 없음(2026-12-20 기준)
real = ar.SHARED.read_text(encoding="utf-8")
_, moved = ar.demote_expired_coupons(
    real, datetime(2026, 12, 20, 15, 0, tzinfo=KST))
check("real data parses, none expired 12-20", moved == [])
_, moved = ar.demote_expired_coupons(
    real, datetime(2027, 1, 20, 9, 0, tzinfo=KST))
check("real data future demotes dated codes", len(moved) >= 3)

# 패치 감지 fixture: DDragon 16.25 vs 라벨 26.24 → 감지, ARC 2.11 감지,
# 제3자 9.9 무시, STS2 동일 버전 무감지
notes = ar.patch_detections(ar.current_labels(),
                            ROOT / "tests" / "048" / "fixtures")
joined = "\n".join(notes)
check("ddragon new patch detected", "26.25" in joined)
check("arc new version detected", "2.11.0" in joined)
check("third-party ignored", "9.9" not in joined)
check("sts2 same version silent", "sts2: Steam 뉴스" not in joined)

# CLI dry-run fixture 종료 코드
r = subprocess.run(
    [sys.executable, str(ROOT / "scripts" / "auto_refresh.py"),
     "--dry-run", "--fixture-dir", str(ROOT / "tests" / "048" / "fixtures"),
     "--now", "2026-12-23T09:00"],
    capture_output=True, text=True)
check("cli exit 0", r.returncode == 0)
check("cli reports moved", "SILVERPALACE1214" in r.stdout
      and "CHANGED=1" in r.stdout)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
