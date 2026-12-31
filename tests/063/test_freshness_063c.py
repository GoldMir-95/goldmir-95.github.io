#!/usr/bin/env python3
"""063-C 데이터 신선도 오프라인 테스트.

- 만료일이 병기된 가이드 언급은 만료 후 정리 경고 대상이 아니다.
- 기한 없는 언급이 한 곳이라도 있으면 경고한다.
- 실제 데이터: SILVERPALACE1214 가이드 언급 전부 만료일 병기,
  쿠폰 점검일 2027-01-01(261-A), 활성 35건(공식 16·확인 중 6).
"""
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
  var VERIFIED_DATE = "2026-12-21";
  var ACTIVE = [
  ];
  var EXPIRED = [
    {"g": "silver", "label": "실버", "code": "DATED1", "s": "dead", "expireAt": "2026-12-22T00:59", "note": "n"},
    {"g": "silver", "label": "실버", "code": "BARE1", "s": "dead", "expireAt": "2026-12-22T00:59", "note": "n"}
  ];
})();
"""
after = datetime(2026, 12, 22, 6, 0, tzinfo=KST)
index = {
    "data/guides/a.json": "쿠폰 DATED1(2026-12-22 00:59 KST까지)를 넣으세요. "
                          "Coupon DATED1 runs until 22 December 2026.",
    "data/guides/b.json": "쿠폰 BARE1를 넣으세요.",
    "data/guides/c.json": "BARE1 (12-22 00:59까지) 병기 " + "설명 " * 80 + "BARE1 단독",
}
eg = ar.expired_mention_warnings(SAMPLE, after, mention_index=index)
check("dated mentions not warned",
      all("DATED1" not in w["message"] for w in eg))
check("bare mention warned once with stale guide count",
      len(eg) == 1 and "BARE1" in eg[0]["message"]
      and "가이드 2곳" in eg[0]["message"])

# 실제 데이터 상태
text = ar.SHARED.read_text(encoding="utf-8")
check("verified date 2027-01-01", 'VERIFIED_DATE = "2027-01-01"' in text)
_, _, active = ar.parse_entries(text.split("\n"), "var ACTIVE = [")
check("active 35 / official 16 / verifying 6 (261-A 2027-01-01 재점검)",
      len(active) == 35
      and sum(1 for e in active if e.get("s") == "official"
              and not e.get("verify")) == 16
      and sum(1 for e in active if e.get("verify")) == 6)
codes = {e["code"] for e in active}
check("GS73XDGELU + SILVERPALACESPB active",
      {"GS73XDGELU", "SILVERPALACESPB"} <= codes)

# 실버 쿠폰 가이드 언급 전부 만료일 병기 (만료 후 오경고 방지)
mentions = ar.code_mentions()
guides = {p: b for p, b in mentions.items()
          if p.startswith("data/guides/") and "SILVERPALACE1214" in b}
check("silver guide mentions all dated",
      len(guides) == 8 and all(
          ar._dated_mention("SILVERPALACE1214", b, "2026-12-22T00:59")
          for b in guides.values()))

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
