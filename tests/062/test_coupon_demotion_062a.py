#!/usr/bin/env python3
"""062-A 실버 쿠폰 SILVERPALACE1214 만료 강등·신선도 회귀 테스트.

경계: 2026-12-22 00:59 KST 정각부터 만료 (공유 데이터·auto_refresh·허브 공통).
"""
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import auto_refresh as ar  # noqa: E402

KST = timezone(timedelta(hours=9))
passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {extra}")


shared = (ROOT / "site/static/js/nexa-shared-data.js").read_text(encoding="utf-8")
feed = (ROOT / "site/extra/feed/index.html").read_text(encoding="utf-8")
silver = (ROOT / "site/extra/silver-palace/index.html").read_text(encoding="utf-8")
my = (ROOT / "site/extra/my/index.html").read_text(encoding="utf-8")

# --- auto_refresh 데이터 강등 경계 ---
before = datetime(2026, 12, 22, 0, 58, tzinfo=KST)
at = datetime(2026, 12, 22, 0, 59, tzinfo=KST)
_, moved_before = ar.demote_expired_coupons(shared, before)
new_text, moved_at = ar.demote_expired_coupons(shared, at)
check("auto_refresh 00:58 강등 없음", moved_before == [])
check("auto_refresh 00:59 SILVERPALACE1214 강등",
      [e["code"] for e in moved_at] == ["SILVERPALACE1214"]
      and moved_at[0]["s"] == "dead")
_, _, active_after = ar.parse_entries(new_text.split("\n"), "var ACTIVE = [")
_, _, expired_after = ar.parse_entries(new_text.split("\n"), "var EXPIRED = [")
check("강등 후 ACTIVE 제외·EXPIRED 1건",
      all(e["code"] != "SILVERPALACE1214" for e in active_after)
      and sum(e["code"] == "SILVERPALACE1214" for e in expired_after) == 1)
warns = ar.collect_warnings(shared, {}, datetime(2026, 12, 21, 12, 49, tzinfo=KST))
check("신선도 긴급 경고(12시간 남음·본문 언급)",
      any(w["level"] == "urgent" and "SILVERPALACE1214" in w["message"]
          and "12시간 10분" in w["message"] for w in warns), str(warns))

# --- 정적 표면 훅 ---
check("실버 허브 쿠폰 카드 2곳 만료 훅",
      silver.count('data-coupon-card data-coupon-expiry="2026-12-22T00:59+09:00"') == 2
      and "applyCouponExpiry" in silver and "data-coupon-chip" in silver)
check("피드 정적 레일 data-until 5건+prune",
      feed.count("data-until=") == 5 and "pruneStaticWeekRail" in feed)
check("피드 점검 end 보강",
      'end: "2026-12-22T12:00"' in feed and 'end: "2026-12-23T12:00"' in feed)
check("MY p-code end=만료 시각",
      'start: "2026-12-22T00:59", end: "2026-12-22T00:59"' in my)

# --- JS 실동작 (node) ---
node_src = r"""
const fs = require("fs");
const root = process.argv[2];
const feed = fs.readFileSync(root + "/site/extra/feed/index.html", "utf8");
const silver = fs.readFileSync(root + "/site/extra/silver-palace/index.html", "utf8");
function grab(src, name) {
  const i = src.indexOf("function " + name + "(");
  if (i < 0) throw new Error("missing " + name);
  let depth = 0;
  for (let j = src.indexOf("{", i); j < src.length; j++) {
    if (src[j] === "{") depth++;
    if (src[j] === "}" && --depth === 0) return src.slice(i, j + 1);
  }
  throw new Error("unbalanced " + name);
}
// 피드 isSoon: 실제 Date 를 경계 전후로 고정
let fakeNow = Date.parse("2026-12-22T00:58:00+09:00");
const RealDate = Date;
global.Date = class extends RealDate {
  constructor(...a) { super(...(a.length ? a : [fakeNow])); }
  static now() { return fakeNow; }
};
eval(["hasTime","toDate","endOf","itemEnd","isSoon"].map(n => grab(feed, n)).join("\n"));
const pCode = { status: "soon", date: "2026-12-22T00:59" };
const wMaint = { status: "soon", date: "2026-12-22T05:00", end: "2026-12-22T12:00" };
const out = {};
out.feedBefore = isSoon(pCode);
fakeNow = Date.parse("2026-12-22T00:59:00+09:00");
out.feedAt = isSoon(pCode);
fakeNow = Date.parse("2026-12-22T06:00:00+09:00");
out.feedMaintOngoing = isSoon(wMaint);
fakeNow = Date.parse("2026-12-22T12:00:00+09:00");
out.feedMaintDone = isSoon(wMaint);
out.feedDoneStatus = isSoon({ status: "done", date: "2027-01-15" });

// 실버 허브 applyCouponExpiry: 최소 가짜 DOM
function el(text) {
  return { textContent: text, disabled: false, _attrs: {},
    removeAttribute(k) { delete this._attrs[k]; },
    querySelector() { return null; } };
}
function card(title, pill) {
  const t = el(title), p = el(pill), btn = el("복사"), note = el("안내");
  const classes = new Set();
  return { _t: t, _p: p, _btn: btn, _note: note,
    classList: { add: c => classes.add(c), contains: c => classes.has(c) },
    getAttribute: () => "2026-12-22T00:59+09:00",
    querySelector(sel) {
      return sel.includes("title") ? t : sel.includes("pill") ? p
        : sel.includes("note") ? note : null;
    },
    querySelectorAll(sel) { return sel.includes("copy") ? [btn] : []; } };
}
const cards = [card("쿠폰", "12/22 00:59까지"), card("활성 쿠폰", "12/22 마감")];
const chip = el("쿠폰 SILVERPALACE1214");
global.document = { querySelectorAll(sel) {
  return sel.includes("card") ? cards : sel.includes("chip") ? [chip] : [];
} };
eval(grab(silver, "applyCouponExpiry"));
out.hubNextBefore = applyCouponExpiry(Date.parse("2026-12-22T00:58:00+09:00"));
out.hubTitleBefore = cards[1]._t.textContent;
out.hubNextAt = applyCouponExpiry(Date.parse("2026-12-22T00:59:00+09:00"));
out.hubTitles = cards.map(c => c._t.textContent);
out.hubPills = cards.map(c => c._p.textContent);
out.hubBtnDisabled = cards.map(c => c._btn.disabled);
out.hubChip = chip.textContent;
out.hubNote = cards[1]._note.textContent;
// 멱등: 다시 불러도 문구 중복 없음
applyCouponExpiry(Date.parse("2026-12-23T00:00:00+09:00"));
out.hubNoteOnce = (cards[1]._note.textContent.match(/더 이상/g) || []).length;
console.log(JSON.stringify(out));
"""
r = subprocess.run(["node", "-e", node_src, "x", str(ROOT)],
                   capture_output=True, text=True)
check("node 실행", r.returncode == 0, r.stderr[-500:])
if r.returncode == 0:
    o = json.loads(r.stdout.strip().splitlines()[-1])
    check("피드 00:58 예정 유지", o["feedBefore"] is True)
    check("피드 00:59 예정 해제(강등)", o["feedAt"] is False)
    check("피드 점검 진행 중 예정 유지·종료 후 해제",
          o["feedMaintOngoing"] is True and o["feedMaintDone"] is False)
    check("피드 done 상태 유지", o["feedDoneStatus"] is False)
    check("허브 만료 전 무변화·다음 경계 반환",
          o["hubTitleBefore"] == "활성 쿠폰"
          and o["hubNextBefore"] == 1797868740000, str(o))
    check("허브 00:59 강등(제목·pill·복사 비활성·칩)",
          o["hubNextAt"] is None
          and o["hubTitles"] == ["쿠폰 (만료)", "만료 쿠폰"]
          and o["hubPills"] == ["만료됨", "만료됨"]
          and o["hubBtnDisabled"] == [True, True]
          and o["hubChip"].endswith("(만료)"), str(o))
    check("허브 만료 안내 1회만", "더 이상 입력할 수 없습니다" in o["hubNote"]
          and o["hubNoteOnce"] == 1)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
