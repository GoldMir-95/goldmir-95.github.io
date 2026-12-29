#!/usr/bin/env python3
"""204-B 묶음 A: 홈 1초 복귀 슬롯 매일 바뀌는 실데이터(D-day) 회귀 테스트.

실행: python3 tests/204b/test_204b_home_deadline.py
- hub.js 203/204-B IIFE 를 최소 DOM 스텁으로 실행해 순수 함수와 실제
  렌더 결과(미복사 배지 칩 HTML)를 검증한다.
- 수치는 전부 기존 공용 소스 nexa-shared-data.js(NEXA_CODES)에서 계산한
  기대값과 대조한다(테스트에도 쿠폰 수·날짜를 하드코딩하지 않음).
- JS 엔진: quickjs(있으면) 또는 node. 둘 다 없으면 SKIP 후 종료 0.
"""
import json, pathlib, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
hub = (ROOT / "site/static/js/hub.js").read_text(encoding="utf-8")
shared = (ROOT / "site/static/js/nexa-shared-data.js").read_text(encoding="utf-8")
fails = []


def chk(cond, msg):
    print(("OK " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


# ---- 정적 계약: 기존 소스 재사용, 날조 수치 없음, 자정 롤오버 존재
chk("api.getEligibleCodes(used, new Date(), reported)" in hub,
    "복귀 슬롯이 NEXA_CODES.getEligibleCodes(기존 공용 데이터) 사용")
chk("data-nx204-deadline" in hub and "data-nx204-dday" in hub,
    "배지 D-day 마커(data-nx204-deadline/dday) 존재")
chk("msUntilNextKstMidnight" in hub and "scheduleMidnight" in hub,
    "KST 자정 롤오버 재렌더 타이머 존재")

marker = "/* ===== 203-B"
iife = hub[hub.index(marker):]

harness = r"""
var __strip = null;
function __node() {
  return { className: "", textContent: "", innerHTML: "", firstChild: null,
    attrs: {}, style: {},
    setAttribute: function (k, v) { this.attrs[k] = v; },
    getAttribute: function (k) { return this.attrs[k] || null; },
    removeAttribute: function () {}, remove: function () {},
    appendChild: function (c) { return c; },
    querySelector: function () { return null; },
    querySelectorAll: function () { return []; },
    classList: { add: function () {}, remove: function () {}, toggle: function () {} },
    addEventListener: function () {} };
}
var __home = __node();
__home.querySelector = function (sel) { return sel === ".nx138-routine" ? __strip : null; };
__home.insertBefore = function (node) { __strip = node; __home.firstChild = node; };
var window = { localStorage: { getItem: function () { return null; },
                               setItem: function () {} },
               addEventListener: function () {} };
var document = { documentElement: { lang: "ko" }, readyState: "complete",
  hidden: false, head: __node(), body: __node(),
  createElement: function () { return __node(); },
  querySelector: function (sel) { return sel === ".nh-home" ? __home : null; },
  querySelectorAll: function () { return []; },
  addEventListener: function () {} };
var location = { pathname: "/ko/" };
var navigator = {};
/* 자정 타이머가 테스트 프로세스를 붙잡지 않게 스텁(스케줄 계산은 순수 함수로 검증) */
var setTimeout = function () { return 0; };
var clearTimeout = function () {};
""" + shared + "\n" + iife + r"""
var api = window.__NEXA203B__;
function it(g, code, dday, expired) {
  return { code: { g: g, code: code, label: g },
           info: { dday: dday, expired: !!expired } };
}
var synth = [it("genshin", "A", 18), it("silver", "B", 0), it("wuwa", "C", 0),
             it("genshin", "D", null), it("starrail", "E", -1, true),
             it("pokemon", "F", 3)];
var real = window.NEXA_CODES.getEligibleCodes({}, new Date(), {});
var realNear = api.nearestDeadline(real);
var manual = null;
real.forEach(function (x) {
  if (x.info && !x.info.expired && typeof x.info.dday === "number" && x.info.dday >= 0)
    manual = manual === null ? x.info.dday : Math.min(manual, x.info.dday);
});
/* 실데이터 일일 감소: 기한 있는 활성 쿠폰은 다음 날 dday 가 정확히 1 줄어든다 */
var dayMs = 86400000, dec = null;
var fixed = new Date("2026-12-28T12:00:00+09:00");
window.NEXA_CODES.getEligibleCodes({}, fixed, {}).forEach(function (x) {
  if (dec || !x.info || typeof x.info.dday !== "number" || x.info.dday < 1) return;
  var next = window.NEXA_CODES.expiryInfo(x.code, new Date(fixed.getTime() + dayMs));
  if (typeof next.dday === "number") dec = { before: x.info.dday, after: next.dday };
});
var out = {
  nearSynth: api.nearestDeadline(synth),
  nearGenshin: api.nearestDeadline(synth, "genshin"),
  nearNone: api.nearestDeadline([it("genshin", "D", null)]),
  labels: [api.deadlineLabel(0), api.deadlineLabel(1), api.deadlineLabel(5),
           api.deadlineLabel(null), api.deadlineLabel(-2)],
  msMidnight: api.msUntilNextKstMidnight(new Date("2026-12-29T23:00:00+09:00")),
  msMidnight2: api.msUntilNextKstMidnight(new Date("2026-12-29T00:30:00+09:00")),
  realCount: real.length, realNear: realNear, manualNear: manual, dec: dec,
  stripHtml: __strip ? __strip.innerHTML : null,
  expectedLabel: realNear ? api.deadlineLabel(realNear.dday) : null
};
if (typeof console !== "undefined") { console.log(JSON.stringify(out)); }
var __RESULT__ = JSON.stringify(out);
"""


def run_js(src):
    try:
        import quickjs
        ctx = quickjs.Context()
        ctx.eval(src.replace("console.log(JSON.stringify(out));", ""))
        return json.loads(ctx.eval("__RESULT__"))
    except ImportError:
        pass
    node = shutil.which("node")
    if not node:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                     encoding="utf-8") as f:
        f.write(src)
        path = f.name
    r = subprocess.run([node, path], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        print(r.stderr[-2000:])
        return {}
    return json.loads(r.stdout.strip().splitlines()[-1])


res = run_js(harness)
if res is None:
    print("SKIP JS 엔진(quickjs/node) 없음")
    sys.exit(1 if fails else 0)
chk(bool(res), "hub.js 204-B IIFE 실행 성공")
if res:
    chk(res["nearSynth"] == {"dday": 0, "count": 2},
        f"nearestDeadline 전체: 오늘 마감 2개 (실제 {res['nearSynth']})")
    chk(res["nearGenshin"] == {"dday": 18, "count": 1},
        f"nearestDeadline 게임별: 만료일 미정 제외 (실제 {res['nearGenshin']})")
    chk(res["nearNone"] is None, "기한 확인 쿠폰 없으면 null(날짜 날조 없음)")
    chk(res["labels"] == ["오늘 마감", "내일 마감", "D-5 마감", "", ""],
        f"deadlineLabel 표기 (실제 {res['labels']})")
    chk(res["msMidnight"] == 3600000 and res["msMidnight2"] == 23.5 * 3600000,
        f"KST 자정까지 ms (실제 {res['msMidnight']}, {res['msMidnight2']})")
    chk((res["realNear"] or {}).get("dday") == res["manualNear"],
        f"실데이터 최근 마감 = 수동 최소 dday {res['manualNear']} "
        f"(미복사 {res['realCount']}개, 실제 {res['realNear']})")
    chk(bool(res["dec"]) and res["dec"]["after"] == res["dec"]["before"] - 1,
        f"실데이터 D-day 일일 감소 (실제 {res['dec']})")
    html = res["stripHtml"] or ""
    if res["realCount"] > 0:
        chk(f'data-nx203-uncopied="{res["realCount"]}"' in html,
            "복귀 슬롯 미복사 배지 = 실데이터 개수")
        if res["realNear"]:
            chk(f'data-nx204-deadline="{res["realNear"]["dday"]}"' in html
                and res["expectedLabel"] in html,
                f"복귀 슬롯 배지에 최근 마감 '{res['expectedLabel']}' 표시")
        else:
            chk("data-nx204-deadline" not in html,
                "기한 확인 쿠폰 없으면 D-day 미표시")
    else:
        chk("data-nx204-deadline" not in html, "미복사 0개면 D-day 미표시")

print(f"\n{'전부 통과' if not fails else f'실패 {len(fails)}건'}")
sys.exit(1 if fails else 0)
