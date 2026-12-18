#!/usr/bin/env python3
"""업무 029-A 검증 — 피드·캘린더 개인화 범위 오류(캘린더 게임 선택 → 피드 관심 게임 합산).

    python3 tests/verify_feed_scope_029a.py

재현(수정 전)
  새 브라우저에서 /calendar/에 들어가 게임 하나만 해제하면 캘린더가 7개 게임을 전부
  true/false로 저장해, /feed/가 나머지 6개를 관심 게임(캘린더 6)으로 합산했습니다.

기대(수정 후)
  A. 피드 집계(nexa:cal:games 해석)
    1) 저장 없음 → 관심 게임 0
    2) 즐겨찾기 1개 / 여러 개 → 각각 1 / N
    3) 직접 저장한 명시적 캘린더 선택({genshin:true} 등) → 해당 게임만 합산(기존 계약 유지)
    4) 예전 캘린더가 남긴 전체 지도(7개 게임 true/false) 중 과반이 true인 필터 상태
       (게임 1개 해제 = 6 true 1 false, 전체 보기 = 7 true, 4 true 3 false) → 합산 0
    5) 예전 전체 지도 중 절반 이하로 좁힌 선택(1 true 6 false, 3 true 4 false) → 고른 게임만 합산
    6) 손상된 JSON·알 수 없는 키 → 안전하게 무시, 피드는 저장값을 바꾸지 않음
  B. 캘린더 저장(nexa:cal:games)
    1) 새 방문: 7개 모두 체크, 저장값 없음
    2) 게임 1개 해제 → {"starrail":false}만 저장(나머지 true 없음) → 새로고침 유지, 피드 0
    3) 3개 해제(4개 체크, 과반) → false만 저장 → 피드 0
    4) 절반 이하로 좁힘(3개·2개·1개 체크) → 고른 게임만 true로 명시 → 피드가 그 수만큼 합산
    5) 전체 해제 → 7개 false, 피드 0
    6) '전체 보기'(resetGames)·전체 칩 → "{}" 저장, 7개 체크, 피드 0
    7) 기존 저장값(예전 전체 지도)은 방문만으로 지우거나 바꾸지 않고, 토글 때 새 형식으로 정리
    8) 기존 즐겨찾기(nexa:favs:v1) 등 다른 저장값은 보존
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
CAL_KEYS = ["genshin", "starrail", "wuwa", "silver", "pokemon", "tft", "ananta"]

PAGE_PRELUDE = r"""
var __RealDate = Date;
var __els = {};
var __winHandlers = {};
var __docHandlers = {};
function __pad(n) { return (n < 10 ? "0" : "") + n; }
var WD_KO = ["일", "월", "화", "수", "목", "금", "토"];

/* 날짜 표시용 최소 Intl — Asia/Seoul(+9h) 기준 */
var Intl = {
  DateTimeFormat: function (locale, opts) {
    opts = opts || {};
    function shifted(date) { return new __RealDate(date.getTime() + 9 * 3600000); }
    this.format = function (date) {
      var k = shifted(date);
      if (opts.weekday && opts.month && opts.day) {
        return (k.getUTCMonth() + 1) + "월 " + k.getUTCDate() + "일 " + WD_KO[k.getUTCDay()];
      }
      if (opts.weekday) return WD_KO[k.getUTCDay()];
      if (opts.hour) return __pad(k.getUTCHours()) + ":" + __pad(k.getUTCMinutes());
      if (opts.year) return k.getUTCFullYear() + "-" + __pad(k.getUTCMonth() + 1) + "-" + __pad(k.getUTCDate());
      return k.getUTCFullYear() + "-" + __pad(k.getUTCMonth() + 1) + "-" + __pad(k.getUTCDate());
    };
    this.formatToParts = function (date) {
      var k = shifted(date);
      return [
        { type: "year", value: String(k.getUTCFullYear()) },
        { type: "month", value: __pad(k.getUTCMonth() + 1) },
        { type: "day", value: __pad(k.getUTCDate()) },
        { type: "hour", value: __pad(k.getUTCHours()) },
        { type: "minute", value: __pad(k.getUTCMinutes()) }
      ];
    };
    this.resolvedOptions = function () { return { timeZone: opts.timeZone || "Asia/Seoul" }; };
  },
  NumberFormat: function () { this.format = function (n) { return String(n); }; }
};

function __attr(tag, name) {
  var m = new RegExp(name + '="([^"]*)"').exec(tag);
  return m ? m[1] : null;
}
function __qsa(el, sel) {
  var html = String(el.innerHTML || "");
  var key = sel + "\n" + html;
  if (el._stubKey === key) return el._stubs;
  var out = [];
  var re, m;
  if (sel === ".gbtn") {
    re = /<button[^>]*class="gbtn[^"]*"[^>]*>/g;
    while ((m = re.exec(html))) {
      (function (tag) {
        var g = __attr(tag, "data-g");
        var st = {
          _g: g, _h: {},
          getAttribute: function (k) { return k === "data-g" ? g : null; },
          hasAttribute: function () { return false; },
          addEventListener: function (t, fn) { (st._h[t] = st._h[t] || []).push(fn); },
          click: function () { (st._h.click || []).forEach(function (fn) { fn(); }); }
        };
        out.push(st);
      })(m[0]);
    }
  } else if (sel === "input") {
    re = /<input[^>]*>/g;
    while ((m = re.exec(html))) {
      (function (tag) {
        var g = __attr(tag, "data-game");
        var st = {
          _g: g, checked: /\bchecked\b/.test(tag), _h: {},
          getAttribute: function (k) { return k === "data-game" ? g : null; },
          hasAttribute: function () { return false; },
          addEventListener: function (t, fn) { (st._h[t] = st._h[t] || []).push(fn); }
        };
        out.push(st);
      })(m[0]);
    }
  }
  el._stubKey = key;
  el._stubs = out;
  return out;
}

function __mkEl(id) {
  var el = {
    id: id, value: "", textContent: "", innerHTML: "", hidden: false, checked: false, disabled: false,
    style: {}, dataset: {}, _a: {}, _h: {}, _stubKey: null, _stubs: [],
    classList: {
      add: function () {}, remove: function () {}, toggle: function () { return false; },
      contains: function () { return false; }
    },
    getAttribute: function (k) { return el._a[k] === undefined ? null : el._a[k]; },
    setAttribute: function (k, v) { el._a[k] = String(v); },
    hasAttribute: function (k) { return el._a[k] !== undefined; },
    addEventListener: function (t, fn) { (el._h[t] = el._h[t] || []).push(fn); },
    focus: function () {}, select: function () {}, scrollIntoView: function () {},
    querySelector: function () { return null; },
    querySelectorAll: function (sel) { return __qsa(el, sel); },
    appendChild: function (c) { return c; }, removeChild: function (c) { return c; },
    closest: function () { return null; },
    getContext: function () { return null; },
    setProperty: function () {}, removeProperty: function () {}
  };
  __els[id] = el;
  return el;
}

var document = {
  documentElement: { dataset: { theme: "dark" }, setAttribute: function () {} },
  body: { appendChild: function () {}, removeChild: function () {} },
  visibilityState: "visible",
  getElementById: function (id) { return __els[id] || __mkEl(id); },
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; },
  createElement: function (tag) { var e = __mkEl("_el_" + tag + "_" + Math.random()); e.tagName = tag; return e; },
  addEventListener: function (t, fn) { (__docHandlers[t] = __docHandlers[t] || []).push(fn); }
};
var window = globalThis;
window.localStorage = {
  _d: {},
  getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { this._d[k] = String(v); },
  removeItem: function (k) { delete this._d[k]; }
};
window.location = { hash: "" };
window.history = { replaceState: function () {}, pushState: function () {} };
window.addEventListener = function (t, fn) { (__winHandlers[t] = __winHandlers[t] || []).push(fn); };
window.setTimeout = function () { return 0; };
window.clearTimeout = function () {};
window.setInterval = function () { return 0; };
window.clearInterval = function () {};
window.matchMedia = function () { return { matches: false, addEventListener: function () {}, addListener: function () {} }; };
window.scrollTo = function () {};
window.navigator = { clipboard: null, language: "ko-KR" };
window.__syncCallbacks = [];
window.NexaSync = { on: function (keys, fn) { window.__syncCallbacks.push({ keys: keys, fn: fn }); return function () {}; } };
var navigator = window.navigator;

/* 캘린더 검사용 조작 도우미 */
function __calInputs() { return __qsa(document.getElementById("game-checks"), "input"); }
function __calChecked() {
  return __calInputs().filter(function (s) { return s.checked; }).map(function (s) { return s._g; });
}
function __calToggle(game) {
  var inputs = __calInputs();
  for (var i = 0; i < inputs.length; i++) {
    if (inputs[i]._g === game) {
      inputs[i].checked = !inputs[i].checked;
      var hs = inputs[i]._h.change || [];
      for (var j = 0; j < hs.length; j++) hs[j]();
      return true;
    }
  }
  return false;
}
function __calClickFilter(game) {
  var btns = __qsa(document.getElementById("filter-list"), ".gbtn");
  for (var i = 0; i < btns.length; i++) {
    if (btns[i]._g === game) { btns[i].click(); return true; }
  }
  return false;
}
"""


def inline_script(path: pathlib.Path) -> str:
    html = path.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    picked = [s for s in scripts if "(function ()" in s]
    if len(picked) != 1:
        raise SystemExit(f"{path}: 인라인 스크립트 1개를 찾을 수 없습니다 (발견 {len(picked)})")
    return picked[0].replace("{{BASE}}", "").replace("{{ORIGIN}}", "https://example.com").replace("{{BUILD_ID}}", "test")


FEED_JS = inline_script(ROOT / "site" / "extra" / "feed" / "index.html")
CAL_JS = inline_script(ROOT / "site" / "extra" / "calendar" / "index.html")


def new_ctx(storage: dict[str, str] | None = None):
    ctx = quickjs.Context()
    ctx.eval(PAGE_PRELUDE)
    if storage:
        for k, v in storage.items():
            ctx.eval("window.localStorage.setItem(%s, %s);" % (json.dumps(k), json.dumps(v)))
    return ctx


def feed_ctx(storage=None):
    ctx = new_ctx(storage)
    ctx.eval(FEED_JS)
    return ctx


def cal_ctx(storage=None):
    ctx = new_ctx(storage)
    ctx.eval(CAL_JS)
    return ctx


def feed_summary(ctx) -> dict:
    return json.loads(ctx.eval("JSON.stringify(window.__NEXAFEED__.interestSummary())"))


def feed_storage(ctx, key: str):
    return ctx.eval("window.localStorage.getItem(%s)" % json.dumps(key))


def cal_storage_obj(ctx) -> dict | None:
    raw = ctx.eval('window.localStorage.getItem("nexa:cal:games")')
    if raw is None:
        return None
    return json.loads(raw)


def full_map(on_games: list[str]) -> str:
    return json.dumps({k: (k in on_games) for k in CAL_KEYS})


def main() -> int:
    problems: list[str] = []
    checks = 0

    def ok(cond: bool, msg: str):
        nonlocal checks
        checks += 1
        if not cond:
            problems.append(msg)

    # ================================================================ A. 피드 집계
    s = feed_summary(feed_ctx({}))
    ok((s["total"], s["favCount"], s["calCount"]) == (0, 0, 0), f"신규(저장 없음) 집계 오류: {s}")

    s = feed_summary(feed_ctx({"nexa:favs:v1": json.dumps([{"slug": "genshin"}])}))
    ok((s["total"], s["favCount"], s["calCount"]) == (1, 1, 0) and s["map"].get("genshin") == "fav",
       f"한 게임(즐겨찾기 1) 집계 오류: {s}")

    s = feed_summary(feed_ctx({"nexa:favs:v1": json.dumps([{"slug": "genshin"}, {"slug": "starrail"}, {"slug": "wuwa"}])}))
    ok((s["total"], s["favCount"], s["calCount"]) == (3, 3, 0), f"여러 게임(즐겨찾기 3) 집계 오류: {s}")

    # 직접 저장한 명시적 캘린더 선택 — 기존 계약 유지
    s = feed_summary(feed_ctx({"nexa:cal:games": json.dumps({"genshin": True})}))
    ok((s["total"], s["calCount"]) == (1, 1) and s["map"].get("genshin") == "cal",
       f"명시적 캘린더 선택(부분 지도) 집계 오류: {s}")

    s = feed_summary(feed_ctx({"nexa:cal:games": json.dumps({"silver": True, "genshin": True, "wuwa": False})}))
    ok((s["total"], s["calCount"]) == (2, 2) and s["map"].get("silver-palace") == "cal" and s["map"].get("genshin") == "cal",
       f"기존 부분 캘린더 지도(silver 별칭·wuwa false) 집계 오류: {s}")

    # 예전 캘린더가 남긴 전체 지도 — 과반 true(필터)는 관심 게임 아님
    legacy_majority = {
        "게임 1개 해제(6 true 1 false)": (full_map([k for k in CAL_KEYS if k != "starrail"]), 0),
        "전체 보기(7 true)": (full_map(CAL_KEYS), 0),
        "과반(4 true 3 false)": (full_map(["genshin", "starrail", "wuwa", "silver"]), 0),
        "전부 해제(0 true 7 false)": (full_map([]), 0),
    }
    for name, (raw, expect) in legacy_majority.items():
        s = feed_summary(feed_ctx({"nexa:cal:games": raw}))
        ok(s["total"] == expect and s["calCount"] == expect,
           f"예전 전체 지도 {name} 합산 오류: 기대 {expect}, 실제 {s['total']} ({s['list']})")

    legacy_minority = {
        "1개 체크(1 true 6 false)": (["genshin"], 1),
        "2개 체크(2 true 5 false)": (["genshin", "starrail"], 2),
        "3개 체크(3 true 4 false)": (["genshin", "starrail", "wuwa"], 3),
    }
    for name, (ons, expect) in legacy_minority.items():
        s = feed_summary(feed_ctx({"nexa:cal:games": full_map(ons)}))
        ok(s["total"] == expect and s["calCount"] == expect and set(s["list"]) == set(ons),
           f"예전 전체 지도 {name} 합산 오류: 기대 {ons}, 실제 {s['list']}")

    # 즐겨찾기 + 예전 전체 지도(과반 필터) → 즐겨찾기만
    ctx = feed_ctx({"nexa:favs:v1": json.dumps([{"slug": "genshin"}, {"slug": "silver-palace"}]),
                    "nexa:cal:games": full_map([k for k in CAL_KEYS if k != "starrail"])})
    s = feed_summary(ctx)
    ok((s["total"], s["favCount"], s["calCount"]) == (2, 2, 0), f"즐겨찾기+과반 필터 합산 오류: {s}")
    ok(feed_storage(ctx, "nexa:favs:v1") == json.dumps([{"slug": "genshin"}, {"slug": "silver-palace"}]) and
       feed_storage(ctx, "nexa:cal:games") == full_map([k for k in CAL_KEYS if k != "starrail"]),
       "피드가 기존 저장값을 변형함")

    # 즐겨찾기 + 예전 전체 지도(소수 선택) → 중복 제거 합산
    ctx = feed_ctx({"nexa:favs:v1": json.dumps([{"slug": "genshin"}]),
                    "nexa:cal:games": full_map(["genshin", "starrail"])})
    s = feed_summary(ctx)
    ok((s["total"], s["favCount"], s["calCount"], s["bothCount"]) == (2, 1, 2, 1) and
       s["map"].get("genshin") == "both" and s["map"].get("starrail") == "cal",
       f"즐겨찾기+소수 캘린더 선택 중복 제거 오류: {s}")

    # 손상/알 수 없는 값
    s = feed_summary(feed_ctx({"nexa:cal:games": "{broken", "nexa:favs:v1": "{broken"}))
    ok(s["total"] == 0, f"손상된 저장값 무시 실패: {s}")
    s = feed_summary(feed_ctx({"nexa:cal:games": json.dumps({"silver": "yes", "unknown-game": True})}))
    ok(s["total"] == 0, f"알 수 없는/비불리언 캘린더 값 무시 실패: {s}")
    s = feed_summary(feed_ctx({"nexa:cal:games": "{}"}))
    ok(s["total"] == 0, f"빈 캘린더 객체 집계 오류: {s}")

    # ================================================================ B. 캘린더 저장·복원
    # 1) 새 방문
    ctx = cal_ctx({})
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS),
       "신규 캘린더: 7개 게임이 모두 체크되지 않음")
    ok(cal_storage_obj(ctx) is None, "신규 캘린더: 열기만 했는데 nexa:cal:games를 저장함")

    # 2) 게임 하나만 해제 — 핵심 재현
    ctx = cal_ctx({})
    ok(ctx.eval('__calToggle("starrail")') is True, "캘린더: starrail 체크박스 토글 실패")
    st = cal_storage_obj(ctx)
    ok(st == {"starrail": False}, f"게임 1개 해제 저장값이 해제 게임만 false여야 함: {st}")
    checked = json.loads(ctx.eval("JSON.stringify(__calChecked())"))
    ok(len(checked) == 6 and "starrail" not in checked, f"게임 1개 해제 체크 상태 오류: {checked}")
    # 새로고침(저장값 재로드)
    raw_after_one = ctx.eval('window.localStorage.getItem("nexa:cal:games")')
    ctx2 = cal_ctx({"nexa:cal:games": raw_after_one})
    checked2 = json.loads(ctx2.eval("JSON.stringify(__calChecked())"))
    ok(set(checked2) == set(checked), f"게임 1개 해제 새로고침 후 체크 상태 불일치: {checked2}")
    fctx = feed_ctx({"nexa:cal:games": raw_after_one})
    fs = feed_summary(fctx)
    ok((fs["total"], fs["calCount"]) == (0, 0), f"게임 1개 해제 후 피드가 나머지를 관심 게임으로 합산: {fs}")

    # 3) 3개 해제(4개 체크, 과반) → false만
    ctx = cal_ctx({})
    for g in ["starrail", "wuwa", "silver"]:
        ctx.eval("__calToggle(%s)" % json.dumps(g))
    st = cal_storage_obj(ctx)
    ok(st == {"starrail": False, "wuwa": False, "silver": False},
       f"과반(4개) 체크 상태에서 false 외 키가 저장됨: {st}")
    fs = feed_summary(feed_ctx({"nexa:cal:games": json.dumps(st)}))
    ok(fs["total"] == 0, f"과반(4개) 필터가 피드 관심 게임으로 합산됨: {fs}")

    # 4) 절반 이하로 좁힘(3개 체크) → 고른 게임만 true
    ctx = cal_ctx({})
    for g in ["starrail", "wuwa", "silver", "pokemon"]:
        ctx.eval("__calToggle(%s)" % json.dumps(g))
    checked = json.loads(ctx.eval("JSON.stringify(__calChecked())"))
    ok(set(checked) == {"genshin", "tft", "ananta"}, f"4개 해제 후 체크 상태 오류: {checked}")
    st = cal_storage_obj(ctx)
    ok(st == {k: (k in ("genshin", "tft", "ananta")) for k in CAL_KEYS},
       f"3개로 좁힌 명시적 선택 저장값 오류: {st}")
    fs = feed_summary(feed_ctx({"nexa:cal:games": json.dumps(st)}))
    ok((fs["total"], fs["calCount"]) == (3, 3) and set(fs["list"]) == {"genshin", "tft", "ananta"},
       f"3개로 좁힌 캘린더 선택 피드 합산 오류: {fs}")

    # 5) 1개만 남김 → true 1개 + false 6개, 피드 1, 새로고침 유지
    ctx = cal_ctx({})
    for g in ["starrail", "wuwa", "silver", "pokemon", "tft", "ananta"]:
        ctx.eval("__calToggle(%s)" % json.dumps(g))
    st = cal_storage_obj(ctx)
    ok(st == {k: (k == "genshin") for k in CAL_KEYS}, f"1개만 남김 저장값 오류: {st}")
    raw_one = ctx.eval('window.localStorage.getItem("nexa:cal:games")')
    ctx2 = cal_ctx({"nexa:cal:games": raw_one})
    ok(json.loads(ctx2.eval("JSON.stringify(__calChecked())")) == ["genshin"],
       "1개만 남김 새로고침 후 체크 상태가 유지되지 않음")
    fs = feed_summary(feed_ctx({"nexa:cal:games": raw_one}))
    ok((fs["total"], fs["calCount"]) == (1, 1) and fs["list"] == ["genshin"],
       f"1개만 남긴 명시적 캘린더 선택 피드 합산 오류: {fs}")

    # 6) 전체 해제 → 모두 false
    ctx = cal_ctx({})
    for g in CAL_KEYS:
        ctx.eval("__calToggle(%s)" % json.dumps(g))
    st = cal_storage_obj(ctx)
    ok(st == {k: False for k in CAL_KEYS}, f"전체 해제 저장값 오류: {st}")
    ok(json.loads(ctx.eval("JSON.stringify(__calChecked())")) == [], "전체 해제 후 체크 상태가 남음")
    ctx2 = cal_ctx({"nexa:cal:games": json.dumps(st)})
    ok(json.loads(ctx2.eval("JSON.stringify(__calChecked())")) == [], "전체 해제 새로고침 후 체크가 되살아남")
    ok(feed_summary(feed_ctx({"nexa:cal:games": json.dumps(st)}))["total"] == 0, "전체 해제 피드 합산이 0이 아님")

    # 7) 전체 보기(resetGames) → "{}" , 7개 체크, 피드 0
    ctx = cal_ctx({})
    ctx.eval('__calToggle("starrail")')
    ctx.eval('__calToggle("wuwa")')
    ctx.eval('window.resetGames()')
    ok(cal_storage_obj(ctx) == {}, f"전체 보기 저장값이 빈 객체가 아님: {cal_storage_obj(ctx)}")
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS), "전체 보기 후 7개 체크가 아님")
    ok(feed_summary(feed_ctx({"nexa:cal:games": "{}"}))["total"] == 0, "전체 보기 후 피드 합산이 0이 아님")

    # 전체 필터 칩(all)
    ctx = cal_ctx({})
    ctx.eval('__calToggle("starrail")')
    ok(ctx.eval('__calClickFilter("all")') is True, "캘린더: 전체 필터 칩 클릭 실패")
    ok(cal_storage_obj(ctx) == {}, f"전체 칩 클릭 저장값 오류: {cal_storage_obj(ctx)}")

    # 8) 예전 전체 지도 — 방문만으로 저장값을 바꾸지 않고, 토글 때 정리
    legacy6 = full_map([k for k in CAL_KEYS if k != "starrail"])
    ctx = cal_ctx({"nexa:cal:games": legacy6})
    ok(cal_storage_obj(ctx) == json.loads(legacy6), "예전 저장값이 캘린더 방문만으로 변형됨")
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(k for k in CAL_KEYS if k != "starrail"),
       "예전 저장값 로드 시 체크 상태 오류")
    ctx.eval('__calToggle("wuwa")')  # 5개 체크(과반) → false만
    st = cal_storage_obj(ctx)
    ok(st == {"starrail": False, "wuwa": False}, f"예전 저장값 토글 후 새 형식 정리 오류: {st}")

    # 예전 전체 지도(소수 선택 1개) — 그대로 관심 게임 1개로 읽힘
    legacy1 = full_map(["genshin"])
    ctx = cal_ctx({"nexa:cal:games": legacy1})
    ok(json.loads(ctx.eval("JSON.stringify(__calChecked())")) == ["genshin"], "예전 소수 선택 로드 오류")
    ok(feed_summary(feed_ctx({"nexa:cal:games": legacy1}))["total"] == 1, "예전 소수 선택 피드 합산 오류")

    # 9) 기존 설정 보존: 즐겨찾기·무관 키는 그대로
    favs_raw = json.dumps([{"slug": "genshin"}, {"slug": "silver-palace"}])
    ctx = cal_ctx({"nexa:favs:v1": favs_raw, "nexa:other:key": "keep"})
    ctx.eval('__calToggle("starrail")')
    ok(ctx.eval('window.localStorage.getItem("nexa:favs:v1")') == favs_raw, "캘린더 조작이 즐겨찾기 설정을 바꿈")
    ok(ctx.eval('window.localStorage.getItem("nexa:other:key")') == "keep", "캘린더 조작이 무관 저장값을 지움")
    # 캘린더 저장값 + 즐겨찾기 합산
    raw_cal = ctx.eval('window.localStorage.getItem("nexa:cal:games")')
    fs = feed_summary(feed_ctx({"nexa:favs:v1": favs_raw, "nexa:cal:games": raw_cal}))
    ok((fs["total"], fs["favCount"], fs["calCount"]) == (2, 2, 0),
       f"즐겨찾기 2개 + 캘린더 1개 해제(필터) 합산 오류: {fs}")

    # 10) 예전 저장값 중 손상/문자열 값 — 캘린더가 죽지 않고 전체 보기로 시작
    ctx = cal_ctx({"nexa:cal:games": "{broken"})
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS),
       "손상된 캘린더 저장값에서 전체 보기로 복구되지 않음")

    print(f"[029-A] 피드·캘린더 개인화 범위 검사 {checks}건 — {'OK' if not problems else '오류 ' + str(len(problems)) + '건'}")
    for p in problems:
        print(f"[029-A] 실패: {p}", file=sys.stderr)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
