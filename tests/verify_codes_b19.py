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
    querySelectorAll: function () { return []; },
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


def main() -> int:
    problems: list[str] = []
    # 합성 코드와 화면 실행이 같은 '지금'을 쓰도록 시각을 한 번만 읽습니다.
    import datetime
    now_ms = int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000)

    core = core_checks(problems)
    codes = codes_page_checks(problems, now_ms)
    my = my_page_checks(problems, now_ms)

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

    if problems:
        for p in problems:
            print("실패:", p, file=sys.stderr)
        print(f"[B-19] 실패 {len(problems)}건", file=sys.stderr)
        return 1
    print("[B-19] 모두 통과 — 공식 확인·미사용·기한 내 코드만 eligible/urgent/soon 에 집계됨")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
