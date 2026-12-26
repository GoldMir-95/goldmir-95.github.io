#!/usr/bin/env python3
"""064-B 실버 쿠폰 SILVERPALACE1214 만료(2026-12-22 00:59 KST) 강등 준비 테스트.

- 경계 전(00:58) 강등 없음·긴급 경고, 정각(00:59)·06:00 정기 실행 시점
  강등 1건(ACTIVE 43→42·EXPIRED 31→32)·잔재 경고 0.
- 가이드 8곳·허브 4곳(calendar/codes/feed/my) 언급 전부 만료일 병기.
- 실버 허브 메타/OG 설명도 만료일 병기(064-B) — 런타임이 못 고치는 정적 표면.
- 기한 없는 메타 언급은 만료 후 hub-meta-expired 경고(합성), 병기하면 무경고.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import auto_refresh as ar  # noqa: E402

KST = timezone(timedelta(hours=9))
CODE, EXPIRY = "SILVERPALACE1214", "2026-12-22T00:59"
passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {extra}")


shared = ar.SHARED.read_text(encoding="utf-8")
# 074-E: 실데이터에는 강등이 이미 반영됨 — 경계 로직 검증은 강등 전 상태를 합성해 수행
check("실데이터 강등 반영(074-E)", shared.index(CODE) > shared.index("var EXPIRED = ["))
_lines = shared.split("\n")
_entry = next(l for l in _lines if CODE in l)
_lines.remove(_entry)
_entry = _entry.replace('"s": "dead"', '"s": "official"')
_lines.insert(_lines.index("  var ACTIVE = [") + 1, _entry)
shared = "\n".join(_lines)
before = datetime(2026, 12, 22, 0, 58, tzinfo=KST)
at = datetime(2026, 12, 22, 0, 59, tzinfo=KST)
run = datetime(2026, 12, 22, 6, 0, tzinfo=KST)

# 130-B: 만료 경계 로직만 본다. 합성 시점(12-22)보다 나중인 현재 허브 갱신일이 내는
# hub-updated 미래 경고는 이 테스트의 대상이 아니라서 걸러낸다.
_, _, active0 = ar.parse_entries(shared.split("\n"), "var ACTIVE = [")
_, _, expired0 = ar.parse_entries(shared.split("\n"), "var EXPIRED = [")
n_active, n_expired = len(active0), len(expired0)

_, moved_before = ar.demote_expired_coupons(shared, before)
check("00:58 강등 없음(조기 강등 금지)", moved_before == [])
warns_before = [w for w in ar.collect_warnings(shared, {}, before) if w["category"] == "expiry"]
check("00:58 긴급 경고 1건·1분 남음",
      len(warns_before) == 1 and warns_before[0]["level"] == "urgent"
      and CODE in warns_before[0]["message"]
      and "1분 남음" in warns_before[0]["message"], str(warns_before))

for label, when in (("00:59 정각", at), ("06:00 정기 실행", run)):
    new_text, moved = ar.demote_expired_coupons(shared, when)
    _, _, active = ar.parse_entries(new_text.split("\n"), "var ACTIVE = [")
    _, _, expired = ar.parse_entries(new_text.split("\n"), "var EXPIRED = [")
    check(f"{label} 강등 1건·ACTIVE {n_active - 1}·EXPIRED {n_expired + 1}",
          [e["code"] for e in moved] == [CODE]
          and moved[0]["s"] == "dead"
          and len(active) == n_active - 1 and len(expired) == n_expired + 1
          and sum(e["code"] == CODE for e in expired) == 1)
    rest = [w for w in ar.collect_warnings(new_text, {}, when) if w["category"] != "hub-updated"]
    check(f"{label} 잔재 경고 0", rest == [], str(rest))

# 표면 전수: 가이드·허브 언급 만료일 병기 (실버 허브 본문은 런타임 훅이라 제외,
# 메타만 별도 검사)
mentions = ar.code_mentions()
guides = {p: b for p, b in mentions.items()
          if p.startswith("data/guides/") and CODE in b}
check("가이드 8곳 언급 전부 만료일 병기",
      len(guides) == 8 and all(ar._dated_mention(CODE, b, EXPIRY)
                               for b in guides.values()))
hubs = {p: b for p, b in mentions.items()
        if p.startswith("site/extra/") and CODE in b}
# 096-A 이후 codes 허브는 이 코드를 언급하지 않는다 — 실버 본문 + 언급 허브가 있는지만 본다.
check("실버 허브 포함 허브 언급 존재",
      "site/extra/silver-palace/index.html" in hubs and len(hubs) >= 1, str(sorted(hubs)))
other_hubs = [p for p in hubs if "silver-palace" not in p]
dated_hubs = [p for p in other_hubs if ar._dated_mention(CODE, hubs[p], EXPIRY)]
check("실버 외 허브 언급 전부 만료일 병기", len(dated_hubs) == len(other_hubs),
      f"{sorted(dated_hubs)} / {sorted(other_hubs)}")

silver = hubs["site/extra/silver-palace/index.html"]
# 100-A·106-B 이후 실버 허브 메타에는 코드가 아예 없다 — 기한 없이 남은 언급이 없는지만 본다.
check("실버 허브 메타에 기한 없는 코드 언급 없음",
      not ar._bare_meta_mention(CODE, silver, EXPIRY))
check("실버 허브 런타임 강등 훅 유지",
      silver.count('data-coupon-card data-coupon-expiry="2026-12-22T00:59+09:00"') == 2
      and "applyCouponExpiry" in silver and "data-coupon-chip" in silver)

# 합성: 기한 없는 메타 언급은 만료 후 경고, 병기하면 무경고
SAMPLE = """(function () {
  var ACTIVE = [
  ];
  var EXPIRED = [
    {"g": "silver", "label": "실버", "code": "BAREMETA1", "s": "dead", "expireAt": "2026-12-22T00:59", "note": "n"},
    {"g": "silver", "label": "실버", "code": "DATEDMETA1", "s": "dead", "expireAt": "2026-12-22T00:59", "note": "n"}
  ];
})();"""
index = {
    "site/extra/x/index.html":
        '<meta name="description" content="쿠폰 BAREMETA1 안내">'
        '<meta property="og:description" content="쿠폰 DATEDMETA1(12-22 00:59까지)">'
        "<p>본문 BAREMETA1 런타임 훅 영역</p>",
}
eg = ar.expired_mention_warnings(SAMPLE, run, mention_index=index)
check("기한 없는 메타 언급만 hub-meta-expired 경고",
      len(eg) == 1 and eg[0]["category"] == "hub-meta-expired"
      and "BAREMETA1" in eg[0]["message"], str(eg))

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
