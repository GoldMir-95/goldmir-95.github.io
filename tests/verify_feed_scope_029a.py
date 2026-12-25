"""업무 031-A 검증 — 과반 휴리스틱 제거 & 캘린더 보기 필터/명시적 관심 분리.

    python3 tests/verify_feed_scope_029a.py

기대(031-A)
  A. 피드 집계(개수 무관 · 휴리스틱 없음)
    1) 즐겨찾기(nexa:favs:v1) 0~7개 각각 그대로 N개
    2) 예전 캘린더 저장값(nexa:cal:games) 전체 지도 N true → N개 (0~7 모두 · 명시 4개 포함 · 3↔4 경계 급변 없음)
    3) 일부 키 명시 저장({genshin:true} 등)·silver 별칭 매핑 유지, 손상/알 수 없는 값 무시
    4) 즐겨찾기와 캘린더 저장값이 겹치면 중복 제거(한 번만), 피드는 저장값 무변형
    5) 캘린더 보기 필터(nexa:cal:view:v1)는 피드가 읽지 않음
  B. 캘린더 보기 필터 격리(표시만 변경)
    1) 새 방문: 7개 체크, 아무것도 저장하지 않음
    2) 0~7개 모든 조합(128상태) 필터 토글 → nexa:cal:view:v1 에만 '꺼 둔 게임(false)' 저장,
       nexa:cal:games·nexa:favs:v1 무변경, 피드 관심 게임 자동 추가 0
    3) 과거 저장값(전체 지도·부분 지도·false 지도·손상 JSON)은 읽기 전용 보존,
       새 보기 키가 없을 때만 첫 화면 필터로 참고, 이후 토글로도 과거 값 무변경
  C. 명시적 관심 반영 버튼(addCheckedToFavs)
    1) 누르기 전에는 자동 등록 없음, 누른 뒤 체크한 게임만 nexa:favs:v1 에 합산(4개 포함, 0개/7개 포함)
    2) 기존 즐겨찾기 항목·순서·속성 보존 + 중복 게임 미추가, 상한 12개 초과 시 기존 유지·초과분 미추가
    3) 손상된 즐겨찾기 값은 덮어쓰지 않음
  D. 새로고침 · 초기화
    1) 보기 필터·명시 추가 결과 새로고침(재로드) 유지
    2) 전체 보기(resetGames)/전체 칩 → 보기 필터만 {} 로 초기화, 즐겨찾기·과거 저장값·피드 관심 게임 무영향
  E. 즐겨찾기 추가 경로 읽기/쓰기 실패 (PR #41 리뷰 반영)
    1) 읽기 실패(getItem throw): 키 부재(null)와 구분해 쓰기 즉시 중단, 기존 값 보존,
       성공 안내 없음(실패 안내 표시), 동기화 이벤트 0회
    2) 쓰기 실패(setItem throw): 기존 값 보존, 성공 안내 없음("저장하지 못했습니다" 표시),
       동기화 이벤트 0회
    3) 각 실패 뒤 저장 가능 상태에서 재시도 시 기존 명조와 새 원신이 각각 한 번씩 남고
       새로고침(재로드) 후에도 유지
"""
#!/usr/bin/env python3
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
CAL_KEYS = ["genshin", "starrail", "wuwa", "silver", "pokemon", "tft", "lol", "ananta"]  # 2026-12-24: 캘린더 ORDER 에 lol 추가(8종)
CAL_KEY = "nexa:cal:games"
VIEW_KEY = "nexa:cal:view:v1"
FAVS_KEY = "nexa:favs:v1"
FAV_SLUG = {
    "genshin": "genshin",
    "starrail": "starrail",
    "wuwa": "wuwa",
    "silver": "silver-palace",
    "pokemon": "pokemon",
    "tft": "tft",
    "lol": "lol",
    "ananta": "ananta",
}
FAV_SLUGS = [FAV_SLUG[k] for k in CAL_KEYS]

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
window.__syncDispatches = [];
window.dispatchEvent = function (ev) { window.__syncDispatches.push(ev && ev.type ? ev.type : "unknown"); return true; };
window.NexaSync = {
  on: function (keys, fn) { window.__syncCallbacks.push({ keys: keys, fn: fn }); return function () {}; },
  emit: function (key) {
    window.dispatchEvent({ type: "nexasync:change", detail: { key: key } });
    return true;
  }
};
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


def _cal_set(ctx, on_games) -> set[str]:
    cur = set(json.loads(ctx.eval("JSON.stringify(__calChecked())")))
    target = set(on_games)
    for g in CAL_KEYS:
        want = g in target
        have = g in cur
        if want != have:
            ctx.eval("__calToggle(%s)" % json.dumps(g))
    return set(json.loads(ctx.eval("JSON.stringify(__calChecked())")))


def main() -> int:
    problems: list[str] = []
    checks = 0

    def ok(cond: bool, msg: str):
        nonlocal checks
        checks += 1
        if not cond:
            problems.append(msg)

    def raw_of(ctx, key: str):
        return ctx.eval("window.localStorage.getItem(%s)" % json.dumps(key))

    def view_obj(ctx):
        raw = raw_of(ctx, VIEW_KEY)
        return None if raw is None else json.loads(raw)

    def favs_list(ctx):
        raw = raw_of(ctx, FAVS_KEY)
        return None if raw is None else json.loads(raw)

    def cal_snapshot(ctx) -> dict[str, str]:
        out = {}
        for k in (FAVS_KEY, CAL_KEY, VIEW_KEY):
            v = raw_of(ctx, k)
            if v is not None:
                out[k] = v
        return out

    def note_text(ctx) -> str:
        return ctx.eval('document.getElementById("fav-sync-note").textContent || ""')

    # ================================================================ A. 피드 집계 (개수 무관 · 휴리스틱 없음)
    s = feed_summary(feed_ctx({}))
    ok((s["total"], s["favCount"], s["calCount"]) == (0, 0, 0), f"신규(저장 없음) 집계 오류: {s}")

    # A-1. 즐겨찾기(nexa:favs:v1) 0~8개 각 상태 — 개수와 무관하게 그대로 N개
    for n in range(len(CAL_KEYS) + 1):
        favs = [{"slug": FAV_SLUGS[i]} for i in range(n)]
        s = feed_summary(feed_ctx({FAVS_KEY: json.dumps(favs)}))
        ok((s["total"], s["favCount"], s["calCount"], s["bothCount"]) == (n, n, 0, 0) and
           set(s["list"]) == set(FAV_SLUGS[:n]),
           f"즐겨찾기 {n}개 집계 오류: 기대 {n}, 실제 {s}")

    # A-2. 예전 캘린더 저장값(nexa:cal:games) 전체 지도 0~8 true — 과반 휴리스틱 없이 N개 (명시 4개 포함)
    for n in range(len(CAL_KEYS) + 1):
        ons = CAL_KEYS[:n]
        expect_slugs = [FAV_SLUG[k] for k in ons]
        s = feed_summary(feed_ctx({CAL_KEY: full_map(ons)}))
        ok((s["total"], s["calCount"], s["favCount"]) == (n, n, 0) and set(s["list"]) == set(expect_slugs),
           f"캘린더 저장값 {n}개(true) 집계 오류: 기대 {n}({expect_slugs}), 실제 total={s['total']} list={s['list']}")

    # A-3. 3↔4 전환 — 과반 경계에서 갑자기 바뀌지 않음 (캘린더 저장값·즐겨찾기 양쪽)
    s3 = feed_summary(feed_ctx({CAL_KEY: full_map(CAL_KEYS[:3])}))
    s4 = feed_summary(feed_ctx({CAL_KEY: full_map(CAL_KEYS[:4])}))
    ok((s3["total"], s3["calCount"]) == (3, 3), f"3개(true) 캘린더 저장값 집계 오류: {s3}")
    ok((s4["total"], s4["calCount"]) == (4, 4), f"4개(true) 캘린더 저장값이 과반 휴리스틱으로 누락됨: {s4}")
    ok(s4["total"] - s3["total"] == 1, f"3↔4 경계에서 관심 게임 수가 급변함: 3개={s3['total']}, 4개={s4['total']}")
    f3 = feed_summary(feed_ctx({FAVS_KEY: json.dumps([{"slug": x} for x in FAV_SLUGS[:3]])}))
    f4 = feed_summary(feed_ctx({FAVS_KEY: json.dumps([{"slug": x} for x in FAV_SLUGS[:4]])}))
    ok((f3["total"], f4["total"]) == (3, 4), f"즐겨찾기 3↔4 전환 오류: 3개={f3['total']}, 4개={f4['total']}")

    # A-4. 명시적 일부/부분 지도 — 기존 계약(별칭·false 무시·비불리언 무시) 유지
    s = feed_summary(feed_ctx({CAL_KEY: json.dumps({"genshin": True})}))
    ok((s["total"], s["calCount"]) == (1, 1) and s["map"].get("genshin") == "cal",
       f"명시적 캘린더 선택(부분 지도) 집계 오류: {s}")
    s = feed_summary(feed_ctx({CAL_KEY: json.dumps({"silver": True, "genshin": True, "wuwa": False})}))
    ok((s["total"], s["calCount"]) == (2, 2) and s["map"].get("silver-palace") == "cal" and s["map"].get("genshin") == "cal",
       f"기존 부분 캘린더 지도(silver 별칭·wuwa false) 집계 오류: {s}")
    s = feed_summary(feed_ctx({CAL_KEY: json.dumps({"silver": "yes", "unknown-game": True})}))
    ok(s["total"] == 0, f"알 수 없는/비불리언 캘린더 값 무시 실패: {s}")
    s = feed_summary(feed_ctx({CAL_KEY: "{}"}))
    ok(s["total"] == 0, f"빈 캘린더 객체 집계 오류: {s}")

    # A-5. 캘린더 보기 필터(nexa:cal:view:v1)는 피드가 읽지 않음
    view_only = json.dumps({"starrail": False, "wuwa": False})
    s = feed_summary(feed_ctx({VIEW_KEY: view_only}))
    ok(s["total"] == 0, f"보기 필터(nexa:cal:view:v1)만으로 피드 관심 게임이 생김: {s}")
    s = feed_summary(feed_ctx({FAVS_KEY: json.dumps([{"slug": "genshin"}]), VIEW_KEY: view_only}))
    ok((s["total"], s["favCount"], s["calCount"]) == (1, 1, 0) and s["map"] == {"genshin": "fav"},
       f"보기 필터가 있는 상태의 피드 집계 오류: {s}")

    # A-6. 즐겨찾기 + 캘린더 저장값 중복 제거 및 저장값 무변형
    favs_raw = json.dumps([{"slug": "genshin"}, {"slug": "silver-palace"}])
    cal_raw = full_map(["genshin", "starrail", "wuwa", "silver"])
    ctx = feed_ctx({FAVS_KEY: favs_raw, CAL_KEY: cal_raw})
    s = feed_summary(ctx)
    ok((s["total"], s["favCount"], s["calCount"], s["bothCount"]) == (4, 2, 4, 2),
       f"즐겨찾기+캘린더 저장값 중복 제거 집계 오류: {s}")
    ok(s["map"] == {"genshin": "both", "silver-palace": "both", "starrail": "cal", "wuwa": "cal"},
       f"즐겨찾기+캘린더 출처 맵 오류: {s['map']}")
    ok(raw_of(ctx, FAVS_KEY) == favs_raw and raw_of(ctx, CAL_KEY) == cal_raw and raw_of(ctx, VIEW_KEY) is None,
       "피드가 기존 저장값을 변형하거나 새 값을 씀")
    # 명시적으로 4개인 경우 + 즐겨찾기 1개 겹침 → 4개(중복 제거)
    ctx = feed_ctx({FAVS_KEY: json.dumps([{"slug": "starrail"}]), CAL_KEY: full_map(CAL_KEYS[:4])})
    s = feed_summary(ctx)
    ok((s["total"], s["favCount"], s["calCount"], s["bothCount"]) == (4, 1, 4, 1) and s["map"].get("starrail") == "both",
       f"명시 4개+즐겨찾기 중복 제거 오류: {s}")

    # A-7. 손상된 저장값 무시
    s = feed_summary(feed_ctx({CAL_KEY: "{broken", FAVS_KEY: "{broken", VIEW_KEY: "{broken"}))
    ok(s["total"] == 0, f"손상된 저장값 무시 실패: {s}")

    # ================================================================ B. 캘린더 보기 필터 격리 (표시만 변경)
    # B-1. 새 방문: 8개 체크, 아무것도 저장하지 않음
    ctx = cal_ctx({})
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS),
       "신규 캘린더: 8개 게임이 모두 체크되지 않음")
    ok(raw_of(ctx, VIEW_KEY) is None and raw_of(ctx, CAL_KEY) is None and raw_of(ctx, FAVS_KEY) is None,
       "신규 캘린더: 열기만 했는데 저장값을 씀")

    # B-2. 0~8개 모든 조합(256상태, Gray 경로로 한 번에 한 게임씩 토글)
    #      → 보기 필터는 nexa:cal:view:v1 에만, nexa:cal:games·nexa:favs:v1 무변경, 피드 자동 추가 0
    def gray_seq(i: int) -> int:
        return 255 ^ (i ^ (i >> 1))

    prev_mask = gray_seq(0)
    ok(prev_mask == 255, "Gray 경로 시작 마스크 오류")
    rep_snap: dict[int, tuple[int, dict[str, str]]] = {8: (255, cal_snapshot(ctx))}
    for i in range(1, 256):
        cur_mask = gray_seq(i)
        diff = prev_mask ^ cur_mask
        bit = diff.bit_length() - 1
        g = CAL_KEYS[bit]
        toggled = ctx.eval("__calToggle(%s)" % json.dumps(g))
        ok(toggled is True, f"캘린더: {g} 체크박스 토글 실패")
        expect_on = [CAL_KEYS[j] for j in range(len(CAL_KEYS)) if (cur_mask >> j) & 1]
        checked = set(json.loads(ctx.eval("JSON.stringify(__calChecked())")))
        ok(checked == set(expect_on), f"보기 필터 상태 불일치(mask={cur_mask}): 기대 {expect_on}, 실제 {sorted(checked)}")
        expect_view = {k: False for k in CAL_KEYS if k not in set(expect_on)}
        ok(view_obj(ctx) == expect_view,
           f"보기 필터 저장값 오류(mask={cur_mask}): 기대 {expect_view}, 실제 {view_obj(ctx)}")
        ok(raw_of(ctx, CAL_KEY) is None, f"보기 필터 변경이 nexa:cal:games 를 씀(mask={cur_mask}): {raw_of(ctx, CAL_KEY)}")
        ok(raw_of(ctx, FAVS_KEY) is None, f"보기 필터 변경이 nexa:favs:v1 을 씀(mask={cur_mask}): {raw_of(ctx, FAVS_KEY)}")
        cnt = cur_mask.bit_count()
        if cnt not in rep_snap:
            rep_snap[cnt] = (cur_mask, cal_snapshot(ctx))
        prev_mask = cur_mask
    ok(set(rep_snap.keys()) == set(range(9)), f"0~8개 각 상태를 모두 방문하지 못함: {sorted(rep_snap.keys())}")
    for cnt in range(9):
        mask, snap = rep_snap[cnt]
        fs = feed_summary(feed_ctx(snap))
        ok(fs["total"] == 0 and fs["calCount"] == 0,
           f"보기 필터 {cnt}개 체크 상태만으로 피드에 관심 게임이 자동 추가됨: {fs} (mask={mask})")
    # 3↔4 체크 상태 전환: 필터를 켜고 끄는 동안 피드에 변화 없음
    ctx2 = cal_ctx({})
    _cal_set(ctx2, CAL_KEYS[:3])
    ok(feed_summary(feed_ctx(cal_snapshot(ctx2)))["total"] == 0, "3개 체크 필터 상태에서 피드 자동 추가")
    _cal_set(ctx2, CAL_KEYS[:4])
    ok(feed_summary(feed_ctx(cal_snapshot(ctx2)))["total"] == 0, "4개 체크 필터 상태에서 피드 자동 추가")
    ok(set(json.loads(ctx2.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS[:4]),
       "캘린더 3↔4 체크 전환 상태 오류")

    # B-3. 과거 저장값(nexa:cal:games)은 읽기 전용 보존, 첫 화면 필터로만 참고
    legacy6 = full_map([k for k in CAL_KEYS if k != "starrail"])
    ctx = cal_ctx({CAL_KEY: legacy6})
    ok(raw_of(ctx, CAL_KEY) == legacy6 and raw_of(ctx, VIEW_KEY) is None,
       "과거 저장값이 캘린더 방문만으로 변형됨")
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(k for k in CAL_KEYS if k != "starrail"),
       "과거 저장값을 첫 화면 보기 필터로 참고하지 못함")
    ctx.eval('__calToggle("wuwa")')
    ok(raw_of(ctx, CAL_KEY) == legacy6, "과거 저장값이 필터 토글 뒤에 변형됨")
    ok(view_obj(ctx) == {"starrail": False, "wuwa": False}, f"토글 뒤 새 보기 필터 저장값 오류: {view_obj(ctx)}")
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(k for k in CAL_KEYS if k not in ("starrail", "wuwa")),
       "과거 저장값 위에서 토글한 보기 상태 오류")
    ok(raw_of(ctx, FAVS_KEY) is None, "과거 저장값 로드·토글이 즐겨찾기를 씀")
    fs = feed_summary(feed_ctx(cal_snapshot(ctx)))
    ok((fs["total"], fs["calCount"]) == (len(CAL_KEYS) - 1, len(CAL_KEYS) - 1),
       f"과거 전체 지도 true 가 피드에서 개수 무관하게 유지되지 않음: {fs}")
    # 과거 저장값 4 true — 명시 4개로 정상 반영 + 필터 토글에 무영향
    legacy4 = full_map(CAL_KEYS[:4])
    ctx = cal_ctx({CAL_KEY: legacy4})
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS[:4]), "과거 4개 선택 로드 오류")
    fs_before = feed_summary(feed_ctx(cal_snapshot(ctx)))
    ok((fs_before["total"], fs_before["calCount"]) == (4, 4), f"과거 4개 선택 피드 집계 오류: {fs_before}")
    ctx.eval('__calToggle("ananta")')
    ok(raw_of(ctx, CAL_KEY) == legacy4, "과거 4개 저장값이 토글 뒤 변형됨")
    fs_after = feed_summary(feed_ctx(cal_snapshot(ctx)))
    ok(fs_after["total"] == 4 and fs_after["calCount"] == 4, f"필터 토글이 과거 저장값 기반 피드 관심 게임을 바꿈: {fs_after}")
    # 과거 부분 지도·false 지도·손상 JSON
    ctx = cal_ctx({CAL_KEY: json.dumps({"genshin": True})})
    ok(raw_of(ctx, CAL_KEY) == json.dumps({"genshin": True}), "과거 부분 지도가 변형됨")
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS),
       "과거 부분 지도에서 보기 필터 기본값 오류")
    ctx = cal_ctx({CAL_KEY: json.dumps({"starrail": False})})
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS) - {"starrail"},
       "과거 false 지도 보기 필터 오류")
    ok(raw_of(ctx, CAL_KEY) == json.dumps({"starrail": False}), "과거 false 지도가 변형됨")
    ctx = cal_ctx({CAL_KEY: "{broken"})
    ok(raw_of(ctx, CAL_KEY) == "{broken" and
       set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS),
       "손상된 과거 저장값에서 전체 보기로 복구되지 않거나 값이 변형됨")
    # 새 보기 키가 있으면 과거 키보다 우선
    ctx = cal_ctx({CAL_KEY: legacy6, VIEW_KEY: json.dumps({"wuwa": False})})
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS) - {"wuwa"},
       "새 보기 필터 키가 과거 저장값보다 우선하지 못함")
    ok(raw_of(ctx, CAL_KEY) == legacy6, "새 보기 키 로드가 과거 저장값을 변형함")

    # ================================================================ C. 명시적 관심 반영 버튼(addCheckedToFavs)
    # C-1. 누르기 전에는 자동 등록 없음, 누른 뒤 체크한 4개만 nexa:favs:v1 에 합산
    ctx = cal_ctx({})
    four = CAL_KEYS[:4]
    got = _cal_set(ctx, four)
    ok(got == set(four), f"4개 체크 상태 설정 실패: {got}")
    ok(raw_of(ctx, FAVS_KEY) is None, "명시 버튼을 누르기 전에 즐겨찾기에 자동 등록됨")
    ok(feed_summary(feed_ctx(cal_snapshot(ctx)))["total"] == 0, "명시 버튼을 누르기 전에 피드 관심 게임이 생김")
    ctx.eval("window.addCheckedToFavs()")
    fl = favs_list(ctx)
    ok(isinstance(fl, list) and len(fl) == 4, f"명시 추가 4개 저장 개수 오류: {fl}")
    ok([x.get("slug") for x in fl] == [FAV_SLUG[g] for g in four], f"명시 추가 4개 slug/순서 오류: {fl}")
    ok(all(all(k in x for k in ("slug", "name", "url", "color", "img")) for x in fl),
       f"명시 추가 항목 모양(MY 즐겨찾기와 같은 slug/name/url/color/img) 누락: {fl}")
    ok(raw_of(ctx, CAL_KEY) is None, "명시 추가가 nexa:cal:games 를 씀")
    fs = feed_summary(feed_ctx(cal_snapshot(ctx)))
    ok((fs["total"], fs["favCount"], fs["calCount"]) == (4, 4, 0) and
       set(fs["list"]) == set(FAV_SLUG[g] for g in four),
       f"명시 추가 4개가 피드에 정상 반영되지 않음: {fs}")
    ok("4개를 추가" in note_text(ctx), f"명시 추가 안내 문구 오류: {note_text(ctx)}")
    # 새로고침(재로드) — 즐겨찾기·피드 유지
    favs_after = raw_of(ctx, FAVS_KEY)
    ctx_re = cal_ctx({FAVS_KEY: favs_after})
    ok(set(json.loads(ctx_re.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS),
       "명시 추가 후 캘린더 재로드에서 보기 필터 기본값 오류")
    ok(feed_summary(feed_ctx({FAVS_KEY: favs_after}))["total"] == 4, "명시 추가 4개가 새로고침 후 사라짐")

    # C-2. 기존 즐겨찾기와 중복 — 기존 항목·순서·속성 보존, 중복 미추가
    existing = [
        {"slug": "genshin", "name": "내 원신", "url": "/custom/genshin/", "color": "#111111",
         "img": "/custom/img.webp", "feat": "내 메모"},
        {"slug": "lol", "name": "리그 오브 레전드", "url": "/lol/", "color": "#c8aa6e",
         "img": "/assets/img/games/lol.webp"}
    ]
    ctx = cal_ctx({FAVS_KEY: json.dumps(existing)})
    _cal_set(ctx, ["genshin", "starrail", "wuwa", "silver"])
    ctx.eval("window.addCheckedToFavs()")
    fl = favs_list(ctx)
    ok(fl[:2] == existing, f"기존 즐겨찾기 항목·속성·순서가 바뀜: {fl[:2]}")
    ok(len(fl) == 5, f"기존 즐겨찾기와 겹치는 게임이 중복 추가됨: {fl}")
    ok([x.get("slug") for x in fl[2:]] == ["starrail", "wuwa", "silver-palace"],
       f"기존 즐겨찾기 뒤에 추가된 게임 오류: {fl[2:]}")
    ok(len({x.get("slug") for x in fl}) == len(fl), "즐겨찾기 목록에 중복 slug 존재")
    before_raw = raw_of(ctx, FAVS_KEY)
    ctx.eval("window.addCheckedToFavs()")
    ok(raw_of(ctx, FAVS_KEY) == before_raw, "이미 추가된 게임을 다시 누르면 저장값이 바뀜")
    ok("이미" in note_text(ctx), f"이미 추가된 상태 안내 문구 오류: {note_text(ctx)}")
    # 기존 즐겨찾기만으로(필터 변경 없이) 피드 중복 제거 유지
    fs = feed_summary(feed_ctx(cal_snapshot(ctx)))
    ok((fs["total"], fs["favCount"]) == (5, 5), f"중복 병합 뒤 피드 집계 오류: {fs}")

    # C-3. 8개 체크 그대로 명시 추가 → 8개, 피드 8개
    ctx = cal_ctx({})
    ctx.eval("window.addCheckedToFavs()")
    fl = favs_list(ctx)
    ok(isinstance(fl, list) and len(fl) == len(FAV_SLUGS) and [x.get("slug") for x in fl] == FAV_SLUGS,
       f"8개 명시 추가 오류: {fl}")
    fs = feed_summary(feed_ctx(cal_snapshot(ctx)))
    ok((fs["total"], fs["favCount"]) == (len(FAV_SLUGS), len(FAV_SLUGS)), f"8개 명시 추가 후 피드 집계 오류: {fs}")

    # C-4. 0개 체크 상태에서 명시 추가 → 변경 없음
    ctx = cal_ctx({FAVS_KEY: json.dumps([{"slug": "lol"}])})
    _cal_set(ctx, [])
    before_raw = raw_of(ctx, FAVS_KEY)
    ctx.eval("window.addCheckedToFavs()")
    ok(raw_of(ctx, FAVS_KEY) == before_raw, "0개 체크 상태에서 명시 추가가 즐겨찾기를 바꿈")
    ok("채울 게임을 먼저 체크하세요" in note_text(ctx), f"0개 체크 안내 문구 오류: {note_text(ctx)}")

    # C-5. 즐겨찾기 상한(12개) — 기존 유지, 초과분만 미추가
    base = [{"slug": s} for s in ["lol", "maplestory", "arc-raiders", "sts2", "gta-6",
                                  "palworld-mobile", "dednet", "codes", "calendar", "my"]]
    ctx = cal_ctx({FAVS_KEY: json.dumps(base)})
    _cal_set(ctx, ["genshin", "starrail", "wuwa", "silver"])
    ctx.eval("window.addCheckedToFavs()")
    fl = favs_list(ctx)
    ok(fl[:10] == base and len(fl) == 12, f"즐겨찾기 상한 처리 오류(기존 10개 보존+2개 추가 기대): len={len(fl) if fl else None}")
    ok([x.get("slug") for x in fl[10:]] == ["genshin", "starrail"],
       f"즐겨찾기 상한에서 추가된 항목 오류: {fl[10:]}")
    ok("추가하지 못했습니다" in note_text(ctx), f"상한 초과 안내 문구 오류: {note_text(ctx)}")

    # C-6. 손상된 즐겨찾기 값은 덮어쓰지 않음
    ctx = cal_ctx({FAVS_KEY: "{bad"})
    _cal_set(ctx, ["genshin", "starrail"])
    ctx.eval("window.addCheckedToFavs()")
    ok(raw_of(ctx, FAVS_KEY) == "{bad", "손상된 즐겨찾기 값을 덮어씀")
    ok("읽을 수 없어" in note_text(ctx), f"손상 즐겨찾기 안내 문구 오류: {note_text(ctx)}")

    # ================================================================ D. 새로고침 · 초기화
    # D-1. 보기 필터 새로고침 유지
    ctx = cal_ctx({})
    _cal_set(ctx, ["genshin", "starrail", "wuwa", "silver"])
    view_raw = raw_of(ctx, VIEW_KEY)
    ctx2 = cal_ctx({VIEW_KEY: view_raw})
    ok(set(json.loads(ctx2.eval("JSON.stringify(__calChecked())"))) == {"genshin", "starrail", "wuwa", "silver"},
       "보기 필터 새로고침 후 체크 상태 불일치")
    ok(raw_of(ctx2, FAVS_KEY) is None and raw_of(ctx2, CAL_KEY) is None, "보기 필터 재로드가 다른 저장값을 씀")

    # D-2. 전체 보기(resetGames) → 보기 필터만 {}, 8개 체크, 즐겨찾기·과거 저장값·피드 무영향
    favs_raw = json.dumps([{"slug": "genshin"}, {"slug": "starrail"}])
    ctx = cal_ctx({FAVS_KEY: favs_raw, CAL_KEY: legacy6})
    _cal_set(ctx, ["genshin", "starrail", "wuwa"])
    ctx.eval("window.resetGames()")
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS), "전체 보기 후 8개 체크가 아님")
    ok(view_obj(ctx) == {}, f"전체 보기 보기 필터 저장값이 빈 객체가 아님: {view_obj(ctx)}")
    ok(raw_of(ctx, FAVS_KEY) == favs_raw, "전체 보기가 즐겨찾기를 바꿈")
    ok(raw_of(ctx, CAL_KEY) == legacy6, "전체 보기가 과거 저장값(nexa:cal:games)을 바꿈")
    fs = feed_summary(feed_ctx(cal_snapshot(ctx)))
    ok((fs["total"], fs["favCount"], fs["calCount"], fs["bothCount"]) == (len(CAL_KEYS), 2, len(CAL_KEYS) - 1, 1),
       f"전체 보기 뒤 피드 집계 오류(즐겨찾기 2 + 과거 7, 중복 1 → 8): {fs}")
    ctx_re = cal_ctx(dict(cal_snapshot(ctx)))
    ok(set(json.loads(ctx_re.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS),
       "전체 보기 새로고침 후 체크 상태 오류")

    # D-3. 전체 필터 칩(all) → 보기 필터만 초기화, 즐겨찾기 보존
    ctx = cal_ctx({FAVS_KEY: favs_raw})
    _cal_set(ctx, ["tft", "ananta"])
    ok(ctx.eval('__calClickFilter("all")') is True, "캘린더: 전체 필터 칩 클릭 실패")
    ok(view_obj(ctx) == {}, f"전체 칩 클릭 보기 필터 저장값 오류: {view_obj(ctx)}")
    ok(set(json.loads(ctx.eval("JSON.stringify(__calChecked())"))) == set(CAL_KEYS), "전체 칩 클릭 후 8개 체크가 아님")
    ok(raw_of(ctx, FAVS_KEY) == favs_raw and raw_of(ctx, CAL_KEY) is None, "전체 칩 클릭이 즐겨찾기/과거 키를 바꿈")

    # D-4. 명시 추가 후 전체 보기·새로고침 — 즐겨찾기는 유지, 보기 필터만 초기화
    ctx = cal_ctx({})
    _cal_set(ctx, four)
    ctx.eval("window.addCheckedToFavs()")
    favs_added = raw_of(ctx, FAVS_KEY)
    ctx.eval("window.resetGames()")
    ok(raw_of(ctx, FAVS_KEY) == favs_added and view_obj(ctx) == {}, "명시 추가 후 전체 보기가 즐겨찾기/보기 필터를 잘못 바꿈")
    ok(feed_summary(feed_ctx({FAVS_KEY: favs_added}))["total"] == 4, "명시 추가 후 초기화에서 피드 4개 유지 실패")

    # D-5. 무관 저장값 보존
    ctx = cal_ctx({"nexa:other:key": "keep", FAVS_KEY: favs_raw})
    _cal_set(ctx, ["genshin"])
    ctx.eval("window.addCheckedToFavs()")
    ok(raw_of(ctx, "nexa:other:key") == "keep", "캘린더 조작이 무관 저장값을 지움")

    # ================================================================ E. 즐겨찾기 추가 경로 읽기/쓰기 실패 (PR #41 리뷰 반영)
    wuwa_fav = {"slug": "wuwa", "name": "명조", "url": "/wuwa/", "color": "#4fd3e0",
                "img": "/assets/img/games/wuwa.webp"}
    favs_only_wuwa = json.dumps([wuwa_fav], ensure_ascii=False)

    def backing_raw(c, key: str):
        """getItem 가 패치된 상태에서도 실제 저장소 값을 직접 읽습니다."""
        k = json.dumps(key)
        return c.eval("(window.localStorage._d[%s] === undefined ? null : window.localStorage._d[%s])" % (k, k))

    def sync_count(c) -> int:
        return c.eval(
            "window.__syncDispatches.filter(function (t) { return t === \"nexasync:change\"; }).length"
        )

    def install_get_failure(c):
        c.eval(
            "window.__favGetThrows = 0; window.__favSetCalls = 0;"
            "window.__realGetItem = window.localStorage.getItem;"
            "window.__realSetItem = window.localStorage.setItem;"
            "window.localStorage.getItem = function (k) {"
            "  if (k === %s) { window.__favGetThrows++; throw new Error('read blocked'); }"
            "  return window.__realGetItem.call(this, k); };"
            "window.localStorage.setItem = function (k, v) {"
            "  if (k === %s) window.__favSetCalls++;"
            "  return window.__realSetItem.call(this, k, v); };"
            % (json.dumps(FAVS_KEY), json.dumps(FAVS_KEY))
        )

    def install_set_failure(c):
        c.eval(
            "window.__favGetCalls = 0; window.__favSetThrows = 0;"
            "window.__realGetItem = window.localStorage.getItem;"
            "window.__realSetItem = window.localStorage.setItem;"
            "window.localStorage.getItem = function (k) {"
            "  if (k === %s) window.__favGetCalls++;"
            "  return window.__realGetItem.call(this, k); };"
            "window.localStorage.setItem = function (k, v) {"
            "  if (k === %s) { window.__favSetThrows++; throw new Error('quota'); }"
            "  return window.__realSetItem.call(this, k, v); };"
            % (json.dumps(FAVS_KEY), json.dumps(FAVS_KEY))
        )

    def restore_storage(c):
        c.eval(
            "if (window.__realGetItem) { window.localStorage.getItem = window.__realGetItem; delete window.__realGetItem; }"
            "if (window.__realSetItem) { window.localStorage.setItem = window.__realSetItem; delete window.__realSetItem; }"
        )

    # E-1. 읽기 실패(getItem throw) — 키 부재와 구분, 기존 값 보존, 쓰기 즉시 중단
    ctx = cal_ctx({FAVS_KEY: favs_only_wuwa})
    _cal_set(ctx, ["genshin"])
    sync_before = sync_count(ctx)
    install_get_failure(ctx)
    ctx.eval("window.addCheckedToFavs()")
    ok(ctx.eval("window.__favGetThrows") >= 1, "읽기 실패 시나리오에서 getItem 예외가 발생하지 않음")
    ok(ctx.eval("window.__favSetCalls") == 0, "읽기 실패 뒤에도 즐겨찾기 쓰기를 시도함")
    ok(backing_raw(ctx, FAVS_KEY) == favs_only_wuwa,
       f"읽기 실패 시 기존 즐겨찾기(명조)가 덮어써짐: {backing_raw(ctx, FAVS_KEY)}")
    note = note_text(ctx)
    ok("추가했습니다" not in note and "읽을 수 없어" in note,
       f"읽기 실패 시 성공 안내가 표시되거나 실패 안내가 없음: {note}")
    ok(sync_count(ctx) == sync_before, "읽기 실패 시 동기화 이벤트가 발생함")
    # 읽기 실패 — 빈 저장소(키 부재)에서도 쓰지 않음
    ctx_empty = cal_ctx({})
    _cal_set(ctx_empty, ["genshin"])
    install_get_failure(ctx_empty)
    ctx_empty.eval("window.addCheckedToFavs()")
    ok(backing_raw(ctx_empty, FAVS_KEY) is None and ctx_empty.eval("window.__favSetCalls") == 0,
       "읽기 실패를 빈 저장소로 간주해 즐겨찾기를 새로 씀")
    ok("추가했습니다" not in note_text(ctx_empty) and "읽을 수 없어" in note_text(ctx_empty),
       f"빈 저장소 읽기 실패 안내 오류: {note_text(ctx_empty)}")
    ok(sync_count(ctx_empty) == 0, "빈 저장소 읽기 실패 시 동기화 이벤트가 발생함")
    # 저장 가능 상태로 복구 후 재시도 — 기존 명조 + 새 원신 각각 한 번, 새로고침 후에도 유지
    restore_storage(ctx)
    ctx.eval("window.addCheckedToFavs()")
    fl = favs_list(ctx)
    ok(isinstance(fl, list) and [x.get("slug") for x in fl] == ["wuwa", "genshin"],
       f"읽기 실패 복구 후 재시도 결과 오류(명조·원신 각 1회 기대): {fl}")
    ok(len(fl) == 2 and len({x.get("slug") for x in fl}) == 2,
       f"읽기 실패 복구 후 재시도 중복/누락: {fl}")
    ok("1개를 추가했습니다" in note_text(ctx), f"읽기 실패 복구 후 성공 안내 오류: {note_text(ctx)}")
    ok(sync_count(ctx) == sync_before + 1,
       f"읽기 실패 복구 후 성공 시 동기화 이벤트가 정확히 1회가 아님: {sync_count(ctx) - sync_before}")
    favs_after_read_retry = raw_of(ctx, FAVS_KEY)
    ctx_re = cal_ctx({FAVS_KEY: favs_after_read_retry})
    fl_re = favs_list(ctx_re)
    ok(isinstance(fl_re, list) and [x.get("slug") for x in fl_re] == ["wuwa", "genshin"],
       f"읽기 실패 복구 후 새로고침에서 명조·원신이 각각 한 번씩 유지되지 않음: {fl_re}")
    fs = feed_summary(feed_ctx({FAVS_KEY: favs_after_read_retry}))
    ok((fs["total"], fs["favCount"]) == (2, 2) and set(fs["list"]) == {"wuwa", "genshin"},
       f"읽기 실패 복구 후 피드에 명조·원신이 각각 한 번씩 반영되지 않음: {fs}")

    # E-2. 쓰기 실패(setItem throw) — 기존 값 보존, 성공 안내/동기화 없음
    ctx = cal_ctx({FAVS_KEY: favs_only_wuwa})
    _cal_set(ctx, ["genshin"])
    sync_before = sync_count(ctx)
    install_set_failure(ctx)
    ctx.eval("window.addCheckedToFavs()")
    ok(ctx.eval("window.__favSetThrows") >= 1, "쓰기 실패 시나리오에서 setItem 예외가 발생하지 않음")
    ok(backing_raw(ctx, FAVS_KEY) == favs_only_wuwa,
       f"쓰기 실패 시 기존 즐겨찾기(명조)가 변형됨: {backing_raw(ctx, FAVS_KEY)}")
    note = note_text(ctx)
    ok("추가했습니다" not in note and note.count("저장하지 못했습니다") >= 1,
       f"쓰기 실패 시 성공 안내가 표시되거나 실패 안내가 없음: {note}")
    ok(sync_count(ctx) == sync_before, "쓰기 실패 시 동기화 이벤트가 발생함")
    # 저장 가능 상태로 복구 후 재시도 — 기존 명조 + 새 원신 각각 한 번, 새로고침 후에도 유지
    restore_storage(ctx)
    ctx.eval("window.addCheckedToFavs()")
    fl = favs_list(ctx)
    ok(isinstance(fl, list) and [x.get("slug") for x in fl] == ["wuwa", "genshin"],
       f"쓰기 실패 복구 후 재시도 결과 오류(명조·원신 각 1회 기대): {fl}")
    ok(len(fl) == 2 and len({x.get("slug") for x in fl}) == 2,
       f"쓰기 실패 복구 후 재시도 중복/누락: {fl}")
    ok("1개를 추가했습니다" in note_text(ctx), f"쓰기 실패 복구 후 성공 안내 오류: {note_text(ctx)}")
    ok(sync_count(ctx) == sync_before + 1,
       f"쓰기 실패 복구 후 성공 시 동기화 이벤트가 정확히 1회가 아님: {sync_count(ctx) - sync_before}")
    favs_after_write_retry = raw_of(ctx, FAVS_KEY)
    ctx_re = cal_ctx({FAVS_KEY: favs_after_write_retry})
    fl_re = favs_list(ctx_re)
    ok(isinstance(fl_re, list) and [x.get("slug") for x in fl_re] == ["wuwa", "genshin"],
       f"쓰기 실패 복구 후 새로고침에서 명조·원신이 각각 한 번씩 유지되지 않음: {fl_re}")
    fs = feed_summary(feed_ctx({FAVS_KEY: favs_after_write_retry}))
    ok((fs["total"], fs["favCount"]) == (2, 2) and set(fs["list"]) == {"wuwa", "genshin"},
       f"쓰기 실패 복구 후 피드에 명조·원신이 각각 한 번씩 반영되지 않음: {fs}")

    print(f"[031-A] 피드·캘린더 명시적 분리 검사 {checks}건 — {'OK' if not problems else '오류 ' + str(len(problems)) + '건'}")
    for p in problems:
        print(f"[031-A] 실패: {p}", file=sys.stderr)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
