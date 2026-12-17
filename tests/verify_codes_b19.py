#!/usr/bin/env python3
"""B-19 검증 — 공통 summarize·코드 센터·MY NEXA의 만료 임박 집계가
'공식 확인(official_active)·미사용·기한 내' 코드만 세는지 확인합니다.

    python3 tests/verify_codes_b19.py

시나리오
  ① official_active 코드 사용 체크 → 사용 취소 시 eligible/urgent/soon 복원 (공통 집계 + 코드 센터 UI)
  ② 7일 경계(6d 23h 59m · 7d 00h 00m · 7d 00h 01m)와 2일(urgent) 경계 판정
  ③ 만료 1초 전 → 1초 후: classifyCodeStatus 가 expired 로 바뀌고 eligible/urgent/soon 에서 제외
  ④ verifying_expiry · unverified · user_reported_success 는 7일 이내여도 urgent/soon/eligible 에서 제외
     (실데이터의 확인 중 코드 + 같은 기준을 쓰는 MY 인라인 스크립트의 배지·집계 포함)

특정 코드 개수나 날짜를 고정하지 않고, 실행 시각(now) 기준 상대 시각으로 합성 코드를 만들어 검증합니다.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

try:
    import quickjs
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: python3 -m pip install -r tests/requirements-dev.txt")

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHARED = (ROOT / "site" / "static" / "js" / "nexa-shared-data.js").read_text(encoding="utf-8")

# 코어 테스트용 최소 prelude (shared-data 만 실행)
CORE_PRELUDE = r"""
var window = globalThis;
window.localStorage = {
  _d: {},
  getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { this._d[k] = String(v); },
  removeItem: function (k) { delete this._d[k]; }
};
"""

# 페이지 인라인 스크립트 실행용 가짜 DOM. getElementById 는 요청된 id 를 가진 객체를 만들어 돌려줍니다.
PAGE_PRELUDE = r"""
var __FIXED_NOW = __FIXED_NOW_ARG__;
var __RealDate = Date;
function __FakeDate(a, b, c, d, e, f, g) {
  if (!(this instanceof __FakeDate)) return new __RealDate(__FIXED_NOW).toString();
  if (arguments.length === 0) return new __RealDate(__FIXED_NOW);
  if (arguments.length === 1) return new __RealDate(a);
  var args = [a, b];
  for (var i = 2; i < arguments.length; i++) args.push(arguments[i]);
  return new (Function.prototype.bind.apply(__RealDate, [null].concat(args)))();
}
__FakeDate.prototype = __RealDate.prototype;
__FakeDate.now = function () { return __FIXED_NOW; };
__FakeDate.UTC = __RealDate.UTC;
__FakeDate.parse = __RealDate.parse;
Date = __FakeDate;

var Intl = {
  DateTimeFormat: function (locale, opts) {
    this.formatToParts = function (date) {
      var k = new __RealDate(date.getTime() + 9 * 3600000);
      function p(n) { return (n < 10 ? "0" : "") + n; }
      return [
        { type: "year", value: String(k.getUTCFullYear()) },
        { type: "month", value: p(k.getUTCMonth() + 1) },
        { type: "day", value: p(k.getUTCDate()) },
        { type: "hour", value: p(k.getUTCHours()) },
        { type: "minute", value: p(k.getUTCMinutes()) }
      ];
    };
  },
  NumberFormat: function () { this.format = function (n) { return String(n); }; }
};

var __els = {};
function __mkEl(id) {
  var el = {
    id: id, textContent: "", innerHTML: "", hidden: false, value: "", checked: false,
    style: {}, dataset: {}, _attrs: {}, _h: {},
    classList: { add: function () {}, remove: function () {}, toggle: function () { return false; }, contains: function () { return false; } },
    addEventListener: function (type, fn) { this._h[type] = fn; },
    setAttribute: function (k, v) { this._attrs[k] = String(v); },
    getAttribute: function (k) { return this._attrs[k] === undefined ? null : this._attrs[k]; },
    hasAttribute: function (k) { return this._attrs[k] !== undefined; },
    querySelector: function () { return null; },
    querySelectorAll: function (sel) {
      /* 게임 칩은 render* 가 innerHTML 로 그립니다 — 그 HTML 의 data-game 을 읽어 실제 클릭 가능한 버튼 대신 씁니다. */
      if (sel === ".co-chip" && String(id).indexOf("chips-") === 0) return __chipsOf(this);
      return [];
    },
    appendChild: function (c) { return c; },
    removeChild: function (c) { return c; },
    closest: function () { return null; },
    focus: function () {}, select: function () {}, scrollIntoView: function () {},
    getContext: function () { return null; },
    setProperty: function () {}, removeProperty: function () {}
  };
  __els[id] = el;
  return el;
}
/* innerHTML 에 그려진 data-game 칩들을 클릭 가능한 스텁 목록으로 돌려줍니다. */
function __chipStubs(el) {
  var html = el.innerHTML || "";
  var re = /data-game="([^"]+)"/g, m, out = [];
  while ((m = re.exec(html))) {
    (function (game) {
      out.push({
        _game: game, _h: {},
        getAttribute: function (k) { return k === "data-game" ? game : null; },
        hasAttribute: function () { return false; },
        addEventListener: function (type, fn) { this._h[type] = fn; },
        click: function () { if (this._h.click) this._h.click(); }
      });
    })(m[1]);
  }
  return out;
}
/* 게임 칩 스텁 — 같은 innerHTML 이면 같은 목록을 재사용합니다(bindChips 핸들러 보존). */
function __chipsOf(el) {
  var key = el.innerHTML || "";
  if (!el._chipCache || el._chipKey !== key) {
    el._chipCache = __chipStubs(el);
    el._chipKey = key;
  }
  return el._chipCache;
}
/* 게임 칩을 누름 — 그 칩에 bindChips 가 붙인 click 핸들러를 실행합니다. */
function __chipClick(boxId, game) {
  var el = __els[boxId];
  if (!el) return false;
  var chips = __chipsOf(el);
  for (var i = 0; i < chips.length; i++) {
    if (chips[i]._game === game) { chips[i].click(); return true; }
  }
  return false;
}
var __docHandlers = {};
var document = {
  documentElement: { dataset: {}, setAttribute: function () {} },
  body: { appendChild: function () {}, removeChild: function () {} },
  visibilityState: "visible",
  getElementById: function (id) { return __els[id] || __mkEl(id); },
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; },
  createElement: function (tag) { var e = __mkEl("_el_" + tag + "_" + Math.random()); e.tagName = tag; return e; },
  addEventListener: function (type, fn) { (__docHandlers[type] = __docHandlers[type] || []).push(fn); }
};
var window = globalThis;
window.localStorage = {
  _d: {},
  getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { this._d[k] = String(v); },
  removeItem: function (k) { delete this._d[k]; }
};
window.location = { hash: "" };
window.history = { replaceState: function () {} };
window.addEventListener = function (type, fn) { (window["_h_" + type] = window["_h_" + type] || []).push(fn); };
window.setTimeout = function () { return 0; };
window.clearTimeout = function () {};
window.setInterval = function () { return 0; };
window.confirm = function () { return false; };
window.alert = function () {};
window.scrollTo = function () {};
window.navigator = { clipboard: null };
var navigator = window.navigator;

function __fireChange(id, checked) {
  var target = {
    checked: checked,
    getAttribute: function (k) { return k === "data-used" ? id : null; },
    hasAttribute: function () { return false; },
    closest: function () { return null; }
  };
  var handlers = __docHandlers.change || [];
  for (var i = 0; i < handlers.length; i++) handlers[i]({ target: target });
}

/* 시각만 흘려보냅니다 — 저장값(localStorage)은 그대로입니다. */
function __setNow(ms) { __FIXED_NOW = ms; }

function __fireVisibility(state) {
  document.visibilityState = state || "visible";
  document.hidden = (state === "hidden");
  var handlers = __docHandlers.visibilitychange || [];
  for (var i = 0; i < handlers.length; i++) handlers[i]({});
  document.hidden = false;
}

function __fireWin(type) {
  var handlers = window["_h_" + type] || [];
  for (var i = 0; i < handlers.length; i++) handlers[i]({});
}

/* MY 의 게임 칩처럼 document 클릭 위임을 쓰는 화면용 클릭 대상. */
function __fireClickFilter(game) {
  var target = {
    tagName: "BUTTON", parentNode: null,
    getAttribute: function (k) { return k === "data-code-filter" ? game : null; },
    hasAttribute: function () { return false; },
    preventDefault: function () {}
  };
  var handlers = __docHandlers.click || [];
  for (var i = 0; i < handlers.length; i++) handlers[i]({ target: target, preventDefault: function () {} });
}
"""


def inline_script(path: pathlib.Path) -> str:
    html = path.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    picked = [s for s in scripts if "(function ()" in s]
    if len(picked) != 1:
        raise SystemExit(f"{path}: 인라인 스크립트 1개를 찾을 수 없습니다 (발견 {len(picked)})")
    return picked[0]


def new_core_ctx():
    ctx = quickjs.Context()
    ctx.eval(CORE_PRELUDE)
    ctx.eval(SHARED)
    return ctx


def new_page_ctx(now_ms: int):
    ctx = quickjs.Context()
    ctx.eval(PAGE_PRELUDE.replace("__FIXED_NOW_ARG__", str(now_ms)))
    ctx.eval(SHARED)
    return ctx


def core_checks(problems: list[str]) -> dict:
    ctx = new_core_ctx()
    result = ctx.eval(r"""
    (function () {
      var C = window.NEXA_CODES;
      var nowMs = Date.now();
      var now = new Date(nowMs);
      var origLen = C.active.length;
      var out = { problems: [], facts: {} };
      function fail(msg) { out.problems.push(msg); }
      function iso(ms) { return new Date(ms).toISOString(); }
      function testCode(name, fields) {
        var c = { g: "starrail", label: "스타레일", code: "B19TEST_" + name, reward: "test", s: "official", src: "https://example.com", ends: "", note: "test" };
        for (var k in fields) c[k] = fields[k];
        return c;
      }
      function push(c) { C.active.push(c); return c; }
      function popTo(n) { C.active.length = n; }
      function usedOnly(codes) {
        var used = {};
        for (var i = 0; i < C.active.length; i++) used[C.usedId(C.active[i])] = true;
        for (var j = 0; j < codes.length; j++) delete used[C.usedId(codes[j])];
        return used;
      }
      function check(name, cond, detail) { if (!cond) fail(name + ": " + detail); }

      /* ---------- ② 7일(168h) · 2일(48h) 경계 ---------- */
      var hour = 3600000, min = 60000;
      var cases = [
        ["b7_6d23h59m", nowMs + 167 * hour + 59 * min, "soon"],
        ["b7_7d00h00m", nowMs + 168 * hour, "soon"],
        ["b7_7d00h01m", nowMs + 168 * hour + min, ""],
        ["b2_47h59m", nowMs + 47 * hour + 59 * min, "urgent"],
        ["b2_48h00m", nowMs + 48 * hour, "urgent"],
        ["b2_48h01m", nowMs + 48 * hour + min, "soon"]
      ];
      out.facts.boundary = {};
      for (var i = 0; i < cases.length; i++) {
        var name = cases[i][0], at = cases[i][1], expectU = cases[i][2];
        popTo(origLen);
        var c = push(testCode(name, { expireAt: iso(at), ends: iso(at) }));
        var info = C.expiryInfo(c, now);
        var sum = C.summarize(usedOnly([c]), now);
        var st = C.classifyCodeStatus(c, now);
        out.facts.boundary[name] = { urgency: info.urgency, hours: info.hours, eligible: sum.eligible, urgent: sum.urgent, soon: sum.soon, status: st };
        check(name, info.urgency === expectU, "urgency=" + JSON.stringify(info.urgency) + " expected=" + JSON.stringify(expectU));
        check(name + "_status", st === "official_active", "status=" + st);
        check(name + "_eligible", sum.eligible === 1, "eligible=" + sum.eligible);
        var eU = expectU === "urgent" ? 1 : 0, eS = expectU === "soon" ? 1 : 0;
        check(name + "_urgent", sum.urgent === eU, "urgent=" + sum.urgent + " expected=" + eU);
        check(name + "_soon", sum.soon === eS, "soon=" + sum.soon + " expected=" + eS);
      }

      /* ---------- ③ 만료 1초 전 → 1초 후 ---------- */
      popTo(origLen);
      var expAt = nowMs + 1000;
      var c3 = push(testCode("expiry_edge", { expireAt: iso(expAt), ends: iso(expAt) }));
      var used3 = usedOnly([c3]);
      var beforeInfo = C.expiryInfo(c3, new Date(nowMs));
      var beforeStatus = C.classifyCodeStatus(c3, new Date(nowMs));
      var beforeSum = C.summarize(used3, new Date(nowMs));
      var afterTime = new Date(expAt + 1000);
      var afterInfo = C.expiryInfo(c3, afterTime);
      var afterStatus = C.classifyCodeStatus(c3, afterTime);
      var afterSum = C.summarize(used3, afterTime);
      out.facts.expiryEdge = { before: { status: beforeStatus, expired: beforeInfo.expired, eligible: beforeSum.eligible, urgent: beforeSum.urgent, soon: beforeSum.soon }, after: { status: afterStatus, expired: afterInfo.expired, eligible: afterSum.eligible, urgent: afterSum.urgent, soon: afterSum.soon } };
      check("exp_before_status", beforeStatus === "official_active" && !beforeInfo.expired, "before=" + beforeStatus + "/" + beforeInfo.expired);
      check("exp_before_counts", beforeSum.eligible === 1 && beforeSum.urgent === 1 && beforeSum.soon === 0, "beforeSum=" + JSON.stringify(beforeSum));
      check("exp_after_status", afterStatus === "expired" && afterInfo.expired, "after=" + afterStatus + "/" + afterInfo.expired);
      check("exp_after_counts", afterSum.eligible === 0 && afterSum.urgent === 0 && afterSum.soon === 0, "afterSum=" + JSON.stringify(afterSum));

      /* ---------- ① 사용 체크 → 사용 취소 복원 ---------- */
      popTo(origLen);
      var cU = push(testCode("used_toggle_urgent", { expireAt: iso(nowMs + 24 * hour), ends: iso(nowMs + 24 * hour) }));
      var cS = push(testCode("used_toggle_soon", { expireAt: iso(nowMs + 100 * hour), ends: iso(nowMs + 100 * hour) }));
      var baseUsed = usedOnly([cU, cS]);
      var sUnused = C.summarize(baseUsed, now);
      var checkUsed = {};
      for (var k in baseUsed) checkUsed[k] = true;
      checkUsed[C.usedId(cU)] = true;
      var sUsedU = C.summarize(checkUsed, now);
      var cancelUsed = {};
      for (var k2 in checkUsed) cancelUsed[k2] = true;
      delete cancelUsed[C.usedId(cU)];
      var sRestored = C.summarize(cancelUsed, now);
      var checkUsedS = {};
      for (var k3 in baseUsed) checkUsedS[k3] = true;
      checkUsedS[C.usedId(cS)] = true;
      var sUsedS = C.summarize(checkUsedS, now);
      out.facts.useToggle = { unused: { eligible: sUnused.eligible, urgent: sUnused.urgent, soon: sUnused.soon }, usedUrgent: { eligible: sUsedU.eligible, urgent: sUsedU.urgent, soon: sUsedU.soon }, restored: { eligible: sRestored.eligible, urgent: sRestored.urgent, soon: sRestored.soon }, usedSoon: { eligible: sUsedS.eligible, urgent: sUsedS.urgent, soon: sUsedS.soon } };
      check("use_unused", sUnused.eligible === 2 && sUnused.urgent === 1 && sUnused.soon === 1, JSON.stringify(sUnused));
      check("use_checked_urgent", sUsedU.eligible === 1 && sUsedU.urgent === 0 && sUsedU.soon === 1, JSON.stringify(sUsedU));
      check("use_cancel_restores", sRestored.eligible === 2 && sRestored.urgent === 1 && sRestored.soon === 1, JSON.stringify(sRestored));
      check("use_checked_soon", sUsedS.eligible === 1 && sUsedS.urgent === 1 && sUsedS.soon === 0, JSON.stringify(sUsedS));

      /* ---------- ④ verifying_expiry · unverified · user_reported_success 제외 ---------- */
      popTo(origLen);
      var expUrgent = nowMs + 24 * hour;
      var expSoon = nowMs + 100 * hour;
      var cOff = push(testCode("state_official", { expireAt: iso(expUrgent), ends: iso(expUrgent) }));
      var cVer = push(testCode("state_verifying", { expireAt: iso(expUrgent), ends: iso(expUrgent), verify: true }));
      var cUnv = push(testCode("state_unverified", { s: "reported", expireAt: iso(expUrgent), ends: iso(expUrgent) }));
      var cSucc = push(testCode("state_success", { s: "reported", report: "success", expireAt: iso(expUrgent), ends: iso(expUrgent) }));
      var used4 = usedOnly([cOff, cVer, cUnv, cSucc]);
      var s4 = C.summarize(used4, now);
      out.facts.nonOfficialExcluded = { eligible: s4.eligible, urgent: s4.urgent, soon: s4.soon, verifyingExpiry: s4.verifyingExpiry, unverified: s4.unverified, userReportedSuccess: s4.userReportedSuccess, statuses: { off: C.classifyCodeStatus(cOff, now), ver: C.classifyCodeStatus(cVer, now), unv: C.classifyCodeStatus(cUnv, now), succ: C.classifyCodeStatus(cSucc, now) } };
      check("nonoff_status", C.classifyCodeStatus(cOff, now) === "official_active" && C.classifyCodeStatus(cVer, now) === "verifying_expiry" && C.classifyCodeStatus(cUnv, now) === "unverified" && C.classifyCodeStatus(cSucc, now) === "user_reported_success", "statuses=" + JSON.stringify(out.facts.nonOfficialExcluded.statuses));
      check("nonoff_counts_urgent", s4.eligible === 1 && s4.urgent === 1 && s4.soon === 0, JSON.stringify(s4));
      check("nonoff_buckets", s4.verifyingExpiry === 1 && s4.unverified === 1 && s4.userReportedSuccess === 1, JSON.stringify(s4));

      /* 같은 3종을 soon 구간(4일 뒤)으로도 확인 */
      popTo(origLen);
      var cOff2 = push(testCode("state_official_soon", { expireAt: iso(expSoon), ends: iso(expSoon) }));
      var cVer2 = push(testCode("state_verifying_soon", { expireAt: iso(expSoon), ends: iso(expSoon), verify: true }));
      var cUnv2 = push(testCode("state_unverified_soon", { s: "reported", expireAt: iso(expSoon), ends: iso(expSoon) }));
      var cSucc2 = push(testCode("state_success_soon", { s: "reported", report: "success", expireAt: iso(expSoon), ends: iso(expSoon) }));
      var s4s = C.summarize(usedOnly([cOff2, cVer2, cUnv2, cSucc2]), now);
      out.facts.nonOfficialExcludedSoon = { eligible: s4s.eligible, urgent: s4s.urgent, soon: s4s.soon };
      check("nonoff_counts_soon", s4s.eligible === 1 && s4s.urgent === 0 && s4s.soon === 1, JSON.stringify(s4s));

      /* 실데이터에 7일 이내 verifying_expiry 코드가 있으면 같은 기준으로 제외되는지 확인 (특정 코드 하드코딩 없음) */
      popTo(origLen);
      var realVerify = null;
      for (var r = 0; r < C.active.length; r++) {
        var rc = C.active[r];
        if (C.classifyCodeStatus(rc, now) !== "verifying_expiry") continue;
        var ri = C.expiryInfo(rc, now);
        if (!ri.expired && (ri.urgency === "urgent" || ri.urgency === "soon")) { realVerify = rc; break; }
      }
      if (realVerify) {
        var svr = C.summarize(usedOnly([realVerify]), now);
        out.facts.realVerifyingExcluded = { code: realVerify.code, tier: C.expiryInfo(realVerify, now).tier, urgency: C.expiryInfo(realVerify, now).urgency, eligible: svr.eligible, urgent: svr.urgent, soon: svr.soon };
        check("real_verifying_excluded", svr.eligible === 0 && svr.urgent === 0 && svr.soon === 0, JSON.stringify(svr));
      } else {
        out.facts.realVerifyingExcluded = null;
      }

      popTo(origLen);
      return JSON.stringify(out);
    })()
    """)
    data = json.loads(result)
    for p in data["problems"]:
        problems.append("[공통 집계] " + p)
    return data["facts"]


def codes_page_checks(problems: list[str], now_ms: int) -> dict:
    """코드 센터 인라인 스크립트를 가짜 DOM 에서 실제 실행 — KPI·마감 임박·사용 취소 복원 확인."""
    ctx = new_page_ctx(now_ms)
    ctx.eval(r"""
    (function () {
      var C = window.NEXA_CODES;
      var hour = 3600000;
      var nowMs = Date.now();
      function iso(ms) { return new Date(ms).toISOString(); }
      var a = { g: "starrail", label: "스타레일", code: "B19UI_OFFICIAL", reward: "test", s: "official", expireAt: iso(nowMs + 24 * hour), ends: iso(nowMs + 24 * hour), note: "test", src: "https://example.com" };
      var b = { g: "starrail", label: "스타레일", code: "B19UI_VERIFY", reward: "test", s: "official", verify: true, expireAt: iso(nowMs + 24 * hour), ends: iso(nowMs + 24 * hour), note: "test", src: "https://example.com" };
      C.active.push(a);
      C.active.push(b);
      window.__B19_UI = { officialId: C.usedId(a), verifyId: C.usedId(b) };
    })()
    """)
    script = inline_script(ROOT / "site" / "extra" / "codes" / "index.html")
    ctx.eval(script)
    result = ctx.eval(r"""
    (function () {
      var C = window.NEXA_CODES;
      var out = { problems: [], facts: {} };
      function fail(msg) { out.problems.push(msg); }
      function check(name, cond, detail) { if (!cond) fail(name + ": " + detail); }
      var ids = window.__B19_UI;
      var now = new Date();

      function snapshot() {
        var sum = C.summarize({}, now);
        return {
          sum: { eligible: sum.eligible, urgent: sum.urgent, soon: sum.soon, eligibleTotal: sum.eligibleTotal },
          kpiSoon: __els["kpi-soon"].textContent,
          kpiUnused: __els["kpi-unused"].textContent,
          activeCount: __els["active-count"].textContent,
          meterTxt: __els["meter-txt"].textContent,
          railSoon: __els["rail-soon"].innerHTML,
          stateCounts: __els["state-counts"].textContent
        };
      }
      var before = snapshot();
      var sum0 = C.summarize({}, now);
      check("ui_kpi_soon_equals_summarize", String(before.kpiSoon) === String(sum0.urgent + sum0.soon), "kpi=" + before.kpiSoon + " expected=" + (sum0.urgent + sum0.soon));
      check("ui_kpi_unused_equals_summarize", before.kpiUnused === sum0.eligible + "/" + sum0.eligibleTotal, before.kpiUnused + " vs " + sum0.eligible + "/" + sum0.eligibleTotal);
      check("ui_active_count_has_eligible", before.activeCount.indexOf("공식 확인 미사용 " + sum0.eligible + " / " + sum0.eligibleTotal) > -1, before.activeCount);
      check("ui_meter_has_eligible", before.meterTxt.indexOf("공식 확인 미사용 " + sum0.eligible + " / " + sum0.eligibleTotal) > -1, before.meterTxt);

      var verifyCode = __els["rail-soon"].innerHTML;
      check("ui_rail_excludes_verifying", verifyCode.indexOf("B19UI_VERIFY") === -1, "rail-soon contains verifying code");
      check("ui_rail_excludes_2026HYFXOXO", verifyCode.indexOf("2026HYFXOXO") === -1, "rail-soon contains 2026HYFXOXO");
      var listHtml = __els["co-list"].innerHTML;
      check("ui_list_contains_official", listHtml.indexOf("B19UI_OFFICIAL") > -1, "co-list missing test official code");

      /* 공식 확인 코드를 사용 체크 → 지표가 1씩 줄고, 해제하면 원래 수치로 복원 */
      __fireChange(ids.officialId, true);
      var used = snapshot();
      var sumUsed = C.summarize(function () { var m = {}; m[ids.officialId] = true; return m; }(), now);
      check("ui_used_kpi_soon", String(used.kpiSoon) === String(sumUsed.urgent + sumUsed.soon), "used.kpi=" + used.kpiSoon + " expected=" + (sumUsed.urgent + sumUsed.soon));
      check("ui_used_kpi_unused", used.kpiUnused === sumUsed.eligible + "/" + sumUsed.eligibleTotal, used.kpiUnused);
      check("ui_used_delta", Number(used.kpiSoon) === Number(before.kpiSoon) - 1, "kpiSoon " + before.kpiSoon + " -> " + used.kpiSoon);
      check("ui_used_rail_removed", used.railSoon.indexOf("B19UI_OFFICIAL") === -1, "rail-soon still contains used code");
      check("ui_used_active_count", used.activeCount.indexOf("공식 확인 미사용 " + sumUsed.eligible + " / " + sumUsed.eligibleTotal) > -1, used.activeCount);

      __fireChange(ids.officialId, false);
      var restored = snapshot();
      check("ui_restored_kpi_soon", String(restored.kpiSoon) === String(before.kpiSoon), before.kpiSoon + " -> " + restored.kpiSoon);
      check("ui_restored_kpi_unused", restored.kpiUnused === before.kpiUnused, before.kpiUnused + " -> " + restored.kpiUnused);
      check("ui_restored_active_count", restored.activeCount === before.activeCount, "activeCount not restored");
      check("ui_restored_meter", restored.meterTxt === before.meterTxt, "meter not restored");
      check("ui_restored_rail", restored.railSoon.indexOf("B19UI_OFFICIAL") > -1, "rail-soon missing restored code");

      out.facts = {
        before: { kpiSoon: String(before.kpiSoon), kpiUnused: before.kpiUnused, activeCount: before.activeCount },
        used: { kpiSoon: String(used.kpiSoon), kpiUnused: used.kpiUnused },
        restored: { kpiSoon: String(restored.kpiSoon), kpiUnused: restored.kpiUnused, activeCountMatches: restored.activeCount === before.activeCount },
        verifyRailHasTestCode: before.railSoon.indexOf("B19UI_VERIFY") > -1
      };
      return JSON.stringify(out);
    })()
    """)
    data = json.loads(result)
    for p in data["problems"]:
        problems.append("[코드 센터 UI] " + p)
    return data["facts"]


def my_page_checks(problems: list[str], now_ms: int) -> dict | None:
    """MY NEXA 인라인 스크립트를 가짜 DOM 에서 실행 — 요약·임박 집계·배지 확인."""
    try:
        ctx = new_page_ctx(now_ms)
        ctx.eval(r"""
        (function () {
          var C = window.NEXA_CODES;
          var hour = 3600000;
          var nowMs = Date.now();
          function iso(ms) { return new Date(ms).toISOString(); }
          var a = { g: "starrail", label: "스타레일", code: "B19MY_OFFICIAL", reward: "test", s: "official", expireAt: iso(nowMs + 24 * hour), ends: iso(nowMs + 24 * hour), note: "test", src: "https://example.com" };
          var b = { g: "starrail", label: "스타레일", code: "B19MY_VERIFY", reward: "test", s: "official", verify: true, expireAt: iso(nowMs + 24 * hour), ends: iso(nowMs + 24 * hour), note: "test", src: "https://example.com" };
          var c = { g: "starrail", label: "스타레일", code: "B19MY_UNVERIFIED", reward: "test", s: "reported", expireAt: iso(nowMs + 24 * hour), ends: iso(nowMs + 24 * hour), note: "test", src: "https://example.com" };
          var d = { g: "starrail", label: "스타레일", code: "B19MY_SUCCESS", reward: "test", s: "reported", report: "success", expireAt: iso(nowMs + 24 * hour), ends: iso(nowMs + 24 * hour), note: "test", src: "https://example.com" };
          C.active.push(a); C.active.push(b); C.active.push(c); C.active.push(d);
        })()
        """)
        script = inline_script(ROOT / "site" / "extra" / "my" / "index.html")
        script = script.replace("{{BASE}}", "").replace("{{ORIGIN}}", "https://example.com").replace("{{BUILD_ID}}", "test")
        ctx.eval(script)
        result = ctx.eval(r"""
        (function () {
          var C = window.NEXA_CODES;
          var out = { problems: [], facts: {} };
          function fail(msg) { out.problems.push(msg); }
          function check(name, cond, detail) { if (!cond) fail(name + ": " + detail); }
          var now = new Date();
          var sum = C.summarize({}, now);
          var summaryEl = __els["codes-summary"];
          var summaryHtml = summaryEl ? summaryEl.innerHTML : "";
          check("my_kpi_codes", __els["kpi-codes"].textContent === sum.eligible + "/" + sum.eligibleTotal, __els["kpi-codes"].textContent + " vs " + sum.eligible + "/" + sum.eligibleTotal);
          check("my_codes_count", __els["codes-count"].textContent === sum.eligible + " / " + sum.eligibleTotal, __els["codes-count"].textContent);
          check("my_summary_soon_count", summaryHtml.indexOf("7일 내 만료 <b>" + (sum.urgent + sum.soon) + "</b>") > -1, summaryHtml);
          check("my_state_counts", __els["codes-state-counts"].textContent.indexOf("만료 확인 중 " + sum.verifyingExpiry) > -1, __els["codes-state-counts"].textContent);
          var listHtml = __els["codes-list"].innerHTML;
          check("my_primary_list_has_official", listHtml.indexOf("B19MY_OFFICIAL") > -1, "codes-list missing official code");
          check("my_primary_list_excludes_verify", listHtml.indexOf("B19MY_VERIFY") === -1, "codes-list contains verifying code");
          check("my_primary_list_excludes_unverified", listHtml.indexOf("B19MY_UNVERIFIED") === -1, "codes-list contains unverified code");
          check("my_primary_list_excludes_success", listHtml.indexOf("B19MY_SUCCESS") === -1, "codes-list contains success-report code");
          /* others 목록: 3종은 표시되지만 '만료 예정' 임박 배지(data-k="soon")는 붙지 않아야 함 */
          var othersHtml = __els["codes-others-list"].innerHTML;
          check("my_others_has_verify", othersHtml.indexOf("B19MY_VERIFY") > -1, "others list missing verifying code");
          var otherItems = (othersHtml.match(/<li class="my-item/g) || []).length;
          var soonBadgesInOthers = (othersHtml.match(/my-tag" data-k="soon"/g) || []).length;
          check("my_others_no_soon_badge_for_non_official", soonBadgesInOthers === 0, "soon badges=" + soonBadgesInOthers + " items=" + otherItems);
          /* 사용 체크 → 해제 복원 (MY 목록에서 토글) */
          var beforeKpi = __els["kpi-codes"].textContent;
          var beforeSummary = __els["codes-summary"].innerHTML;
          __fireChange("starrail:B19MY_OFFICIAL", true);
          check("my_used_kpi", __els["kpi-codes"].textContent === (sum.eligible - 1) + "/" + sum.eligibleTotal, __els["kpi-codes"].textContent);
          check("my_used_summary_soon", __els["codes-summary"].innerHTML.indexOf("7일 내 만료 <b>" + (sum.urgent + sum.soon - 1) + "</b>") > -1, __els["codes-summary"].innerHTML);
          __fireChange("starrail:B19MY_OFFICIAL", false);
          check("my_restored_kpi", __els["kpi-codes"].textContent === beforeKpi, beforeKpi + " -> " + __els["kpi-codes"].textContent);
          check("my_restored_summary", __els["codes-summary"].innerHTML === beforeSummary, "codes-summary not restored");
          out.facts = {
            kpiCodes: beforeKpi,
            summarySoon: sum.urgent + sum.soon,
            verifyingExpiry: sum.verifyingExpiry,
            othersItems: otherItems,
            soonBadgesInOthers: soonBadgesInOthers,
            restored: __els["kpi-codes"].textContent === beforeKpi
          };
          return JSON.stringify(out);
        })()
        """)
        data = json.loads(result)
        for p in data["problems"]:
            problems.append("[MY UI] " + p)
        return data["facts"]
    except Exception as exc:  # noqa: BLE001
        problems.append(f"[MY UI] MY 인라인 스크립트 실행 실패: {exc}")
        return None


# ---------------------------------------------------------------------------
# 게임 범위(선택 게임) + 저장값 변화 없는 만료 후 탭 복귀 검증 (PR #6 리뷰 #1·#2)
# ---------------------------------------------------------------------------
# A·B 두 게임에 공식 미사용 코드를 1개씩만 둔 최소 데이터.
# __A_HOURS__/__B_HOURS__ 시간 뒤 만료 — 실제 데이터의 다른 코드는 모두 지웁니다(C.active.length = 0).
SCOPE_SETUP = r"""
(function () {
  var C = window.NEXA_CODES;
  var hour = 3600000;
  var nowMs = Date.now();
  function iso(ms) { return new Date(ms).toISOString(); }
  C.active.length = 0;
  var ga = C.order[0], gb = C.order[1];
  var aEnd = iso(nowMs + __A_HOURS__ * hour);
  var bEnd = iso(nowMs + __B_HOURS__ * hour);
  var a = { g: ga, label: C.games[ga].label, code: "SCOPE_A", reward: "test", s: "official", expireAt: aEnd, ends: aEnd, note: "scope test", src: "https://example.com" };
  var b = { g: gb, label: C.games[gb].label, code: "SCOPE_B", reward: "test", s: "official", expireAt: bEnd, ends: bEnd, note: "scope test", src: "https://example.com" };
  C.active.push(a);
  C.active.push(b);
  window.__SCOPE = { ga: ga, gb: gb, aId: C.usedId(a), bId: C.usedId(b), aEnd: aEnd, bEnd: bEnd };
})()
"""


def scope_core_checks(problems: list[str], now_ms: int) -> dict:
    """summarize 의 3번째 인자(gameFilter) — 2인자 호출 호환과 범위별 집계."""
    ctx = new_core_ctx()
    ctx.eval(SCOPE_SETUP.replace("__A_HOURS__", "24").replace("__B_HOURS__", "24").replace("Date.now()", "%d" % now_ms))
    result = ctx.eval(r"""
    (function () {
      var C = window.NEXA_CODES;
      var S = window.__SCOPE;
      var out = { problems: [], facts: {} };
      function fail(m) { out.problems.push(m); }
      function check(n, c, d) { if (!c) fail(n + ": " + d); }
      var now = new Date(__FIXED_NOW__);
      var all = C.summarize({}, now);
      var allAlias = C.summarize({}, now, "all");
      var a = C.summarize({}, now, S.ga);
      var both = C.summarize({}, now, [S.ga, S.gb]);
      var b = C.summarize({}, now, S.gb);
      check("core_total_2arg", all.total === 2, "total=" + all.total);
      check("core_scoped_flag_off", all.scoped === false && all.scope === "all", JSON.stringify({ scoped: all.scoped, scope: all.scope }));
      check("core_all_compat", allAlias.total === all.total && allAlias.eligible === all.eligible && allAlias.urgent === all.urgent, JSON.stringify([all, allAlias]));
      check("core_a_total", a.total === 1 && a.eligible === 1 && a.eligibleTotal === 1 && a.urgent === 1 && a.soon === 0, JSON.stringify(a));
      check("core_a_scoped", a.scoped === true && a.scope === S.ga, JSON.stringify({ scoped: a.scoped, scope: a.scope }));
      check("core_b_total", b.total === 1 && b.eligible === 1 && b.urgent === 1, JSON.stringify(b));
      check("core_both_total", both.total === 2 && both.eligible === 2 && both.urgent === 2 && both.scoped === true, JSON.stringify(both));
      var usedA = {}; usedA[S.aId] = true;
      var aUsed = C.summarize(usedA, now, S.ga);
      var allUsed = C.summarize(usedA, now);
      check("core_a_used", aUsed.eligible === 0 && aUsed.eligibleTotal === 1 && aUsed.urgent === 0, JSON.stringify(aUsed));
      check("core_all_used", allUsed.eligible === 1 && allUsed.urgent === 1, JSON.stringify(allUsed));
      out.facts = { all: { total: all.total, eligible: all.eligible, urgent: all.urgent, soon: all.soon, scoped: all.scoped },
                    a: { total: a.total, eligible: a.eligible, eligibleTotal: a.eligibleTotal, urgent: a.urgent, scoped: a.scoped, scope: a.scope },
                    both: { total: both.total, eligible: both.eligible, urgent: both.urgent } };
      return JSON.stringify(out);
    })()
    """.replace("__FIXED_NOW__", str(now_ms)))
    data = json.loads(result)
    for p in data["problems"]:
        problems.append("[게임 범위 집계] " + p)
    return data["facts"]


def codes_scope_checks(problems: list[str], now_ms: int, a_hours: int = 24, b_hours: int = 24, tag: str = "") -> dict:
    """코드 센터 — 전체 2 → A 선택 1 → 사용 0 → 취소 1 → 저장값 변경 없이 만료 후 탭 복귀 0."""
    ctx = new_page_ctx(now_ms)
    ctx.eval(SCOPE_SETUP.replace("__A_HOURS__", str(a_hours)).replace("__B_HOURS__", str(b_hours)))
    ctx.eval(inline_script(ROOT / "site" / "extra" / "codes" / "index.html"))
    result = ctx.eval(r"""
    (function () {
      var S = window.__SCOPE;
      var out = { problems: [], facts: {} };
      function fail(m) { out.problems.push(m); }
      function check(n, c, d) { if (!c) fail(n + ": " + d); }
      function el(id) { return __els[id] || { textContent: "", innerHTML: "", hidden: false }; }
      function snap() {
        var n = el("kpi-scope-note");
        return {
          active: String(el("kpi-active").textContent),
          soon: String(el("kpi-soon").textContent),
          unused: String(el("kpi-unused").textContent),
          activeLabel: String(el("kpi-active-label").textContent),
          soonLabel: String(el("kpi-soon-label").textContent),
          activeCount: String(el("active-count").textContent),
          meter: String(el("meter-txt").textContent),
          rail: String(el("rail-soon").innerHTML),
          railScope: String(el("rail-soon-scope").textContent),
          list: String(el("co-list").innerHTML),
          noteHidden: !!n.hidden,
          noteText: String(n.textContent)
        };
      }
      function has(hay, needle) { return String(hay).indexOf(needle) > -1; }
      var nowMs = Date.now();
      var step = {};

      /* ① 전체(필터 없음) — A·B 두 게임 모두 */
      var s0 = snap();
      step.all = { active: s0.active, soon: s0.soon, unused: s0.unused, railScope: s0.railScope };
      check("codes_all_active", s0.active === "2", s0.active);
      check("codes_all_soon", s0.soon === "2", s0.soon);
      check("codes_all_unused", s0.unused === "2/2", s0.unused);
      check("codes_all_rail_has_a", has(s0.rail, "SCOPE_A"), s0.rail);
      check("codes_all_rail_has_b", has(s0.rail, "SCOPE_B"), s0.rail);
      check("codes_all_note_hidden", s0.noteHidden === true, "scope note should be hidden for 전체");
      check("codes_all_rail_scope", s0.railScope === "D-7 이내", s0.railScope);

      /* ② A 게임만 선택 — KPI·요약·목록·#rail-soon 이 함께 1개 */
      check("codes_chip_click", __chipClick("chips-active", S.ga) === true, "chip not found for " + S.ga);
      var s1 = snap();
      step.aSelected = { active: s1.active, soon: s1.soon, unused: s1.unused, rail: s1.rail, railScope: s1.railScope, note: s1.noteText, soonLabel: s1.soonLabel };
      check("codes_a_active", s1.active === "1", s1.active);
      check("codes_a_soon", s1.soon === "1", s1.soon);
      check("codes_a_unused", s1.unused === "1/1", s1.unused);
      check("codes_a_rail_has_a", has(s1.rail, "SCOPE_A"), s1.rail);
      check("codes_a_rail_excludes_b", !has(s1.rail, "SCOPE_B"), s1.rail);
      check("codes_a_list_excludes_b", !has(s1.list, "SCOPE_B"), "co-list still has other game code");
      check("codes_a_soon_label", has(s1.soonLabel, "· "), s1.soonLabel);
      check("codes_a_note_shown", s1.noteHidden === false && has(s1.noteText, "전체 5게임 기준"), s1.noteText);
      check("codes_a_note_full_ref", has(s1.noteText, "7일 내 만료 2개"), s1.noteText);
      check("codes_a_rail_scope_full", has(s1.railScope, "전체 2"), s1.railScope);

      /* ③ 사용 체크 → 0 */
      __fireChange(S.aId, true);
      var s2 = snap();
      step.used = { soon: s2.soon, unused: s2.unused, rail: s2.rail };
      check("codes_used_soon", s2.soon === "0", s2.soon);
      check("codes_used_unused", s2.unused === "0/1", s2.unused);
      check("codes_used_rail_empty", !has(s2.rail, "SCOPE_A"), s2.rail);

      /* ④ 사용 취소 → 1 복원 */
      __fireChange(S.aId, false);
      var s3 = snap();
      step.cancelled = { soon: s3.soon, unused: s3.unused, railHasA: has(s3.rail, "SCOPE_A") };
      check("codes_cancel_soon", s3.soon === "1", s3.soon);
      check("codes_cancel_unused", s3.unused === "1/1", s3.unused);
      check("codes_cancel_rail", has(s3.rail, "SCOPE_A"), s3.rail);

      /* ⑤ 저장값은 그대로 두고 A 만료 시각을 넘긴 뒤 탭 복귀(visibilitychange) → 0 */
      var usedAfterCancel = String(window.localStorage.getItem("nexa:codes:used"));
      __setNow(nowMs + 24 * 3600000 + 60000);
      var usedAfterClock = String(window.localStorage.getItem("nexa:codes:used"));
      check("codes_no_storage_change", usedAfterCancel === usedAfterClock, "storage changed while the clock moved: " + usedAfterCancel + " / " + usedAfterClock);
      __fireVisibility("visible");
      var s4 = snap();
      step.afterExpiry = { soon: s4.soon, unused: s4.unused, active: s4.active, rail: s4.rail, note: s4.noteText };
      check("codes_expiry_soon", s4.soon === "0", s4.soon);
      check("codes_expiry_unused", s4.unused === "0/0", s4.unused);
      check("codes_expiry_rail_empty", has(s4.rail, "7일 안에 닫히는 코드가 없습니다"), s4.rail);
      check("codes_expiry_note_full_zero", has(s4.noteText, "7일 내 만료 0개"), s4.noteText);

      /* ⑥ focus·pageshow 도 같은 경로 — 시계를 되돌리면 다시 1, 넘기면 다시 0 */
      __setNow(nowMs);
      __fireWin("focus");
      check("codes_focus_recompute", snap().soon === "1", snap().soon);
      __setNow(nowMs + 24 * 3600000 + 60000);
      __fireWin("pageshow");
      check("codes_pageshow_recompute", snap().soon === "0", snap().soon);

      out.facts = step;
      out.facts.handlers = { docVisibility: (__docHandlers.visibilitychange || []).length, winFocus: (window["_h_focus"] || []).length, winPageshow: (window["_h_pageshow"] || []).length };
      return JSON.stringify(out);
    })()
    """)
    data = json.loads(result)
    for p in data["problems"]:
        problems.append(f"[코드 센터 범위{tag}] " + p)
    return data["facts"]


def my_scope_checks(problems: list[str], now_ms: int) -> dict | None:
    """MY NEXA — 게임 칩 범위의 임박 수·목록과 저장값 변경 없는 만료 후 탭 복귀."""
    try:
        ctx = new_page_ctx(now_ms)
        ctx.eval(SCOPE_SETUP.replace("__A_HOURS__", "24").replace("__B_HOURS__", "24"))
        script = inline_script(ROOT / "site" / "extra" / "my" / "index.html")
        script = script.replace("{{BASE}}", "").replace("{{ORIGIN}}", "https://example.com").replace("{{BUILD_ID}}", "test")
        ctx.eval(script)
        result = ctx.eval(r"""
        (function () {
          var S = window.__SCOPE;
          var out = { problems: [], facts: {} };
          function fail(m) { out.problems.push(m); }
          function check(n, c, d) { if (!c) fail(n + ": " + d); }
          function el(id) { return __els[id] || { textContent: "", innerHTML: "", hidden: false }; }
          function summary() { return String(el("codes-summary").innerHTML); }
          function listHtml() { return String(el("codes-list").innerHTML); }
          function has(hay, needle) { return String(hay).indexOf(needle) > -1; }
          var nowMs = Date.now();
          var step = {};

          /* 전체 — 두 게임 합 2 */
          step.all = { summary: summary(), count: String(el("codes-count").textContent) };
          check("my_all_soon", has(step.all.summary, "7일 내 만료 <b>2</b>"), step.all.summary);
          check("my_all_count", step.all.count === "2 / 2", step.all.count);
          check("my_all_list_has_both", has(listHtml(), "SCOPE_A") && has(listHtml(), "SCOPE_B"), "codes-list missing a game");

          /* A 게임 칩 — 목록도 요약도 1, 전체 참고치 2 를 구분 표시 */
          __fireClickFilter(S.ga);
          step.aSelected = { summary: summary(), list: listHtml() };
          check("my_a_list_has_a", has(step.aSelected.list, "SCOPE_A"), "codes-list missing A");
          check("my_a_list_excludes_b", !has(step.aSelected.list, "SCOPE_B"), "codes-list still has B");
          check("my_a_soon_scoped", has(step.aSelected.summary, "7일 내 만료 <b>1</b> (전체 2)"), step.aSelected.summary);
          check("my_a_unused_scoped", has(step.aSelected.summary, "공식 확인 미사용 <b>1</b>개 (전체 <b>2</b>개)"), step.aSelected.summary);

          /* 사용 → 0 */
          __fireChange(S.aId, true);
          step.used = { summary: summary(), list: listHtml() };
          check("my_used_soon", has(step.used.summary, "7일 내 만료 <b>0</b> (전체 1)"), step.used.summary);

          /* 취소 → 1 */
          __fireChange(S.aId, false);
          step.cancelled = { summary: summary() };
          check("my_cancel_soon", has(step.cancelled.summary, "7일 내 만료 <b>1</b> (전체 2)"), step.cancelled.summary);

          /* 저장값 변경 없이 A 만료 통과 후 탭 복귀 → 0 */
          var usedBefore = String(window.localStorage.getItem("nexa:codes:used"));
          __setNow(nowMs + 24 * 3600000 + 60000);
          check("my_no_storage_change", usedBefore === String(window.localStorage.getItem("nexa:codes:used")), "storage changed");
          __fireVisibility("visible");
          step.afterExpiry = { summary: summary(), list: listHtml(), emptyHidden: !!el("codes-empty").hidden };
          check("my_expiry_soon", has(step.afterExpiry.summary, "7일 내 만료 <b>0</b> (전체 0)"), step.afterExpiry.summary);
          check("my_expiry_list_empty", !has(step.afterExpiry.list, "SCOPE_A"), "codes-list still shows expired code");
          check("my_expiry_empty_shown", step.afterExpiry.emptyHidden === false, "codes-empty should be visible");

          /* focus 복귀도 같은 경로 */
          __setNow(nowMs);
          __fireWin("focus");
          step.focusBack = { summary: summary() };
          check("my_focus_recompute", has(step.focusBack.summary, "7일 내 만료 <b>1</b> (전체 2)"), step.focusBack.summary);

          out.facts = step;
          out.facts.handlers = { docVisibility: (__docHandlers.visibilitychange || []).length, winFocus: (window["_h_focus"] || []).length, winPageshow: (window["_h_pageshow"] || []).length };
          return JSON.stringify(out);
        })()
        """)
        data = json.loads(result)
        for p in data["problems"]:
            problems.append("[MY 범위] " + p)
        return data["facts"]
    except Exception as exc:  # noqa: BLE001
        problems.append(f"[MY 범위] MY 인라인 스크립트 실행 실패: {exc}")
        return None


def codes_scope_isolated_check(problems: list[str], now_ms: int) -> dict:
    """A=24h · B=48h — A 만료 후에도 B 가 남아 ‘선택 범위 0 vs 전체 1’ 이 갈리는지 확인."""
    ctx = new_page_ctx(now_ms)
    ctx.eval(SCOPE_SETUP.replace("__A_HOURS__", "24").replace("__B_HOURS__", "48"))
    ctx.eval(inline_script(ROOT / "site" / "extra" / "codes" / "index.html"))
    result = ctx.eval(r"""
    (function () {
      var S = window.__SCOPE;
      var out = { problems: [], facts: {} };
      function fail(m) { out.problems.push(m); }
      function check(n, c, d) { if (!c) fail(n + ": " + d); }
      function el(id) { return __els[id] || { textContent: "", innerHTML: "", hidden: false }; }
      function has(hay, needle) { return String(hay).indexOf(needle) > -1; }
      var nowMs = Date.now();
      __chipClick("chips-active", S.ga);
      check("iso_a_soon_before", String(el("kpi-soon").textContent) === "1", String(el("kpi-soon").textContent));
      var before = String(el("kpi-scope-note").textContent);
      __setNow(nowMs + 24 * 3600000 + 60000);
      __fireVisibility("visible");
      var soon = String(el("kpi-soon").textContent);
      var note = String(el("kpi-scope-note").textContent);
      var rail = String(el("rail-soon").innerHTML);
      check("iso_a_soon_after", soon === "0", soon);
      check("iso_a_rail_empty", has(rail, "7일 안에 닫히는 코드가 없습니다"), rail);
      check("iso_full_ref_keeps_b", has(note, "7일 내 만료 1개"), note);
      out.facts = { before: before, afterSoon: soon, afterNote: note, afterRail: rail };
      return JSON.stringify(out);
    })()
    """)
    data = json.loads(result)
    for p in data["problems"]:
        problems.append("[코드 센터 범위(분리)] " + p)
    return data["facts"]


def main() -> int:
    problems: list[str] = []
    # 합성 코드와 화면 실행이 같은 '지금'을 쓰도록 시각을 한 번만 읽습니다.
    import datetime
    now_ms = int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000)

    core = core_checks(problems)
    codes = codes_page_checks(problems, now_ms)
    my = my_page_checks(problems, now_ms)
    scope_core = scope_core_checks(problems, now_ms)
    codes_scope = codes_scope_checks(problems, now_ms)
    codes_iso = codes_scope_isolated_check(problems, now_ms)
    my_scope = my_scope_checks(problems, now_ms)

    print("[B-19] 공통 summarize 검증 —",
          "OK" if not any(p.startswith("[공통 집계]") for p in problems) else "오류")
    print("       7일 경계:", json.dumps(core["boundary"], ensure_ascii=False))
    print("       만료 전/후:", json.dumps(core["expiryEdge"], ensure_ascii=False))
    print("       사용/취소:", json.dumps(core["useToggle"], ensure_ascii=False))
    print("       상태 제외(urgent):", json.dumps(core["nonOfficialExcluded"], ensure_ascii=False))
    print("       상태 제외(soon):", json.dumps(core["nonOfficialExcludedSoon"], ensure_ascii=False))
    print("       실데이터 확인 중 코드 제외:", json.dumps(core.get("realVerifyingExcluded"), ensure_ascii=False))

    print("[B-19] 코드 센터 UI 검증 —",
          "OK" if not any(p.startswith("[코드 센터 UI]") for p in problems) else "오류",
          "·", json.dumps(codes, ensure_ascii=False))
    print("[B-19] MY NEXA UI 검증 —",
          "OK" if my is not None and not any(p.startswith("[MY UI]") for p in problems) else "오류",
          "·", json.dumps(my, ensure_ascii=False))

    print("[B-19] 게임 범위 집계(summarize 3인자) —",
          "OK" if not any(p.startswith("[게임 범위 집계]") for p in problems) else "오류",
          "·", json.dumps(scope_core, ensure_ascii=False))
    print("[B-19] 흐름(코드 센터) 전체 2 → A 선택 1 → 사용 0 → 취소 1 → 저장값 변경 없는 만료 후 탭 복귀 0 —",
          "OK" if not any(p.startswith("[코드 센터 범위]") for p in problems) else "오류",
          "·", json.dumps(codes_scope, ensure_ascii=False))
    print("[B-19] 선택 범위 0 vs 전체 1(A=24h·B=48h) —",
          "OK" if not any(p.startswith("[코드 센터 범위(분리)]") for p in problems) else "오류",
          "·", json.dumps(codes_iso, ensure_ascii=False))
    print("[B-19] 흐름(MY NEXA) 전체 2 → A 선택 1 → 사용 0 → 취소 1 → 저장값 변경 없는 만료 후 탭 복귀 0 —",
          "OK" if my_scope is not None and not any(p.startswith("[MY 범위]") for p in problems) else "오류",
          "·", json.dumps(my_scope, ensure_ascii=False))

    if problems:
        for p in problems:
            print("실패:", p, file=sys.stderr)
        print(f"[B-19] 실패 {len(problems)}건", file=sys.stderr)
        return 1
    print("[B-19] 모두 통과 — 공식 확인·미사용·기한 내 코드만 eligible/urgent/soon 에 집계되고,\n        게임 선택 범위와 저장값 변경 없는 만료 후 탭 복귀가 코드 센터·MY 에서 같은 값으로 다시 그려짐")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
