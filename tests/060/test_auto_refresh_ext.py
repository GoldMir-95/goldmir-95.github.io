#!/usr/bin/env python3
"""060-C auto_refresh 확장 오프라인 테스트."""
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
  var VERIFIED_DATE = "2026-12-17";
  var ACTIVE = [
    {"g": "silver", "label": "실버", "code": "SOON1", "s": "official", "expireAt": "2026-12-22T00:59", "ends": "2026-12-22T00:59", "note": "n"},
    {"g": "genshin", "label": "원신", "code": "LATER1", "s": "official", "expireDate": "2027-02-12", "ends": "2027-02-12", "note": "n"},
    {"g": "genshin", "label": "원신", "code": "DUP", "s": "official", "expireAt": "2026-12-01T00:00+09:00", "ends": "", "note": "n"},
    {"g": "genshin", "label": "원신", "code": "DUP", "s": "official", "expireAt": "2026-12-01T00:00+09:00", "ends": "", "note": "n"},
    {"g": "wuwa", "label": "명조", "code": "KEEP1", "s": "official", "ends": "", "note": "n"}
  ];
  var EXPIRED = [
  ];
})();
"""
now = datetime(2026, 12, 21, 9, 0, tzinfo=KST)

# 만료 임박: 7일 이내만
up = ar.upcoming_expiry(SAMPLE, now)
check("upcoming soon only", len(up) == 1 and "SOON1" in up[0])

# tz 오프셋 있는 expireAt + 중복 항목 둘 다 강등 (동등성 필터 버그 회귀)
out, moved = ar.demote_expired_coupons(SAMPLE, now)
check("tz-aware expired moved", [e["code"] for e in moved] == ["DUP", "DUP"])
check("stay keeps rest", out.split("var EXPIRED")[0].count('"code"') == 3)

# 신선도: 점검일 4일 경과 경고, 라벨 불일치 없음(실데이터 라벨 기준)
warns = ar.freshness_warnings(SAMPLE, ar.current_labels(), now)
check("verified stale warned", any("점검일" in w for w in warns))
check("no label mismatch on real labels",
      not any("라벨 갱신" in w for w in warns))
# 낡은 라벨을 주면 불일치 감지 (원신 허브 제목 7.3 > 7.2)
labels = dict(ar.current_labels(), genshin="버전 7.2 기준")
warns2 = ar.freshness_warnings(SAMPLE, labels, now)
check("stale label detected", any("genshin" in w and "7.3" in w
                                  for w in warns2))
# 점검일 이내면 경고 없음
fresh = SAMPLE.replace("2026-12-17", "2026-12-20")
check("fresh verified silent",
      not any("점검일" in w
              for w in ar.freshness_warnings(fresh, {}, now)))

# http_version_sources fixture 감지
src = {"slug": "starrail", "url": "https://example.com/v",
       "regex": r"version: ([\d.]+)"}
check("http version parsed",
      ar.detect_http_version(src, ROOT / "tests" / "060" / "fixtures")
      == "4.8.1")
check("http missing fixture skipped",
      ar.detect_http_version(src, ROOT / "tests" / "048" / "fixtures")
      is None)

# CLI: 경고 플래그 + --strict 종료 코드 3
r = subprocess.run(
    [sys.executable, str(ROOT / "scripts" / "auto_refresh.py"), "--dry-run",
     "--fixture-dir", str(ROOT / "tests" / "048" / "fixtures"),
     "--now", "2026-12-21T09:00"], capture_output=True, text=True)
check("cli warnings flag", r.returncode == 0 and "NEEDS_REVIEW=1" in r.stdout
      and "SILVERPALACE1214" in r.stdout)
r = subprocess.run(
    [sys.executable, str(ROOT / "scripts" / "auto_refresh.py"), "--dry-run",
     "--strict", "--fixture-dir", str(ROOT / "tests" / "048" / "fixtures"),
     "--now", "2026-12-21T09:00"], capture_output=True, text=True)
check("cli strict exit 3", r.returncode == 3)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
