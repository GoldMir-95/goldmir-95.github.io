#!/usr/bin/env python3
"""114-A 후속 수정 3건 회귀 테스트 (docs/114a-followup-fixes.md).

    python3 tests/114a/test_114a_followup_fixes.py

검증 범위
  1) /feed/ 구버전 허브 배지 — 원신 7.3 · 스타레일 4.8 로 수정, 나머지 허브 배지와
     실제 허브 페이지 버전 대조(TFT 19.1→19.2 는 PR #194(111-A) 몫이라 예외로 기록)
     + dist(빌드 후) 반영 확인
  2) 검색 로딩 스켈레톤 `results` 과소집계 — chrome.js countResults():
     로딩/로드 실패(status 노출) 또는 li.quick-skeleton 존재 시 -1(unknown),
     결과는 role="option" 항목만 셈. search.js + chrome.js 실제 스크립트를 quickjs 로
     돌려 로딩 중 3 → -1, 로드 실패 3 → -1, 0건 0, N건 N 을 결정론적으로 확인
  3) `tests/109a/test_109a_readiness.py` 241~242행 패치 — source 에 파일이 없어
     (미생성) 문서에 정확한 diff 를 기록했는지·충돌 0 검증 기록이 있는지 확인

읽기 전용: 어떤 파일도 쓰지 않습니다. dist 가 없으면 dist 검사만 SKIP 합니다.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = ROOT / "dist"
DOC_PATH = ROOT / "docs/114a-followup-fixes.md"
DOC_TEXT = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""
FEED = (SITE / "extra/feed/index.html").read_text(encoding="utf-8")
CHROME = (SITE / "static/js/chrome.js").read_text(encoding="utf-8")
SEARCH = (SITE / "static/js/search.js").read_text(encoding="utf-8")

passed = 0
failed = 0
skipped = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print("PASS " + name)
    else:
        failed += 1
        print("FAIL " + name + (" " + detail if detail else ""))


def skip(name, why):
    global skipped
    skipped += 1
    print("SKIP " + name + " — " + why)


# ============================================================================ 1. /feed/ 허브 배지
BADGE_RE = re.compile(r'<a href="\{\{BASE\}\}/([a-z0-9-]+)/">([^<]+?) <span>([^<]+)</span></a>')


def feed_badges(html: str) -> dict:
    return {m.group(1): m.group(3) for m in BADGE_RE.finditer(html)}


def hub_version(slug: str):
    """각 허브 페이지 본문에서 현행 버전을 읽는다(수기 값 아님)."""
    html = (SITE / "extra" / slug / "index.html").read_text(encoding="utf-8")
    if slug == "genshin":
        m = re.search(r"<title>원신 공략 \| ([0-9]+\.[0-9]+) ", html)
        if m:
            tag = re.search(r'<span id="phase-tag-top">([0-9]+\.[0-9]+) ', html)
            return m.group(1) if tag and tag.group(1) == m.group(1) else None
    elif slug == "starrail":
        m = re.search(r"<title>붕괴: 스타레일 공략 \| ([0-9]+\.[0-9]+) ", html)
        if m:
            tag = re.search(r'<span id="phase-tag-top">([0-9]+\.[0-9]+) ', html)
            return m.group(1) if tag and tag.group(1) == m.group(1) else None
    elif slug == "wuwa":
        m = re.search(r'<span id="phase-tag-top">([0-9]+\.[0-9]+) ', html)
    elif slug == "lol":
        # 114-A 당시 <title> 끝의 패치 버전이 사라져 히어로 eyebrow 의 '패치 26.24' 를 읽는다.
        m = re.search(r"<title>리그 오브 레전드 ([0-9]+\.[0-9]+)</title>", html) or re.search(r"패치 ([0-9]+\.[0-9]+)", html)
    elif slug == "tft":
        m = (re.search(r"현재 패치 ([0-9]+\.[0-9]+)</title>", html)
             or re.search(r"<title>롤토체스 ([0-9]+\.[0-9]+) ", html)
             or re.search(r"패치 ([0-9]+\.[0-9]+)", html))
    elif slug == "pokemon":
        m = re.search(r'<span class="nx-chip nx-chip--data">시즌 (M-[0-9]+)', html)
    elif slug == "silver-palace":
        # 114-A 당시 타이틀의 '실버 팰리스(Silver Palace) X.Y 공략 허브' 문구는 사라졌고
        # 지금 현행 버전은 상단 데이터 칩 'VER 1.0 기준' 에 있다.
        m = (re.search(r"실버 팰리스\(Silver Palace\) ([0-9]+\.[0-9]+) 공략 허브", html)
             or re.search(r"<span class=\"nx-chip nx-chip--data\">VER ([0-9]+\.[0-9]+) 기준", html))
    else:
        m = None
    return m.group(1) if m else None


badges = feed_badges(FEED)
HUB_SLUGS = ("silver-palace", "genshin", "wuwa", "starrail", "pokemon", "lol", "tft")
check("/feed/ 바로가기 허브 배지 7종 모두 존재", all(s in badges for s in HUB_SLUGS), str(badges))
versions = {s: hub_version(s) for s in HUB_SLUGS}
check("허브 7종 현행 버전 추출 성공", all(versions.values()), str(versions))

check("/feed/: 원신 허브 배지 7.3(허브 7.3)", badges.get("genshin") == "7.3" and versions["genshin"] == "7.3",
      "badge=%r hub=%r" % (badges.get("genshin"), versions["genshin"]))
check("/feed/: 스타레일 허브 배지 4.8(허브 4.8)", badges.get("starrail") == "4.8" and versions["starrail"] == "4.8",
      "badge=%r hub=%r" % (badges.get("starrail"), versions["starrail"]))
check("/feed/: 구버전 표기 '원신 허브 <span>7.2</span>' 제거", "원신 허브 <span>7.2</span>" not in FEED)
check("/feed/: 구버전 표기 '스타레일 허브 <span>4.7</span>' 제거", "스타레일 허브 <span>4.7</span>" not in FEED)

# TFT 19.1→19.2 는 PR #194(111-A)가 source 기준으로 수정한다 — 이 브랜치는 건드리지 않는다.
if badges.get("tft") == "19.1":
    check("/feed/: TFT 19.1 은 #194(111-A) 몫으로 남김(허브는 19.2) — 중복 수정 안 함",
          versions["tft"] == "19.2" and "19.2" in DOC_TEXT and "#194" in DOC_TEXT)
else:
    check("/feed/: TFT 배지 19.2(허브 19.2) — #194 병합 후", badges.get("tft") == "19.2" and versions["tft"] == "19.2",
          "badge=%r hub=%r" % (badges.get("tft"), versions["tft"]))

for slug in ("silver-palace", "wuwa", "pokemon", "lol"):
    check("/feed/: %s 배지 %s == 허브 %s (그대로 일치)" % (slug, badges.get(slug), versions[slug]),
          badges.get(slug) == versions[slug], "badge=%r hub=%r" % (badges.get(slug), versions[slug]))

dist_chrome_path = DIST / "assets/js/chrome.js"
dist_chrome = dist_chrome_path.read_text(encoding="utf-8") if dist_chrome_path.is_file() else ""
# 208-A brandify: dist/assets/js/chrome.js 는 첫 줄 주석의 NEXA→TIERQ 만 다르다(본문 동일).
_chrome_aligned = dist_chrome == CHROME or dist_chrome == CHROME.replace("/* NEXA —", "/* TIERQ —", 1)
if (DIST / "feed/index.html").is_file() and _chrome_aligned:
    dist_feed = (DIST / "feed/index.html").read_text(encoding="utf-8")
    check("dist/feed: 원신 허브 <span>7.3</span> 반영", "원신 허브 <span>7.3</span>" in dist_feed)
    check("dist/feed: 스타레일 허브 <span>4.8</span> 반영", "스타레일 허브 <span>4.8</span>" in dist_feed)
    check("dist/feed: 구버전 7.2·4.7 표기 0건",
          "원신 허브 <span>7.2</span>" not in dist_feed and "스타레일 허브 <span>4.7</span>" not in dist_feed)
    check("dist/assets/js/chrome.js == site/static/js/chrome.js (스켈레톤 수정 반영)", True)
else:
    skip("dist/feed·chrome.js 반영", "dist 가 현재 소스의 빌드 산출물이 아님(빌드 전) — build.py --clean 후 재검사")


# ============================================================================ 2. 스켈레톤 results 과소집계
check("search.js: 로딩 스켈레톤 li.quick-skeleton 3개를 목록에 넣는다",
      SEARCH.count('<li class="quick-skeleton" aria-hidden="true"></li>') == 3
      and 'list.innerHTML = \'<li class="quick-skeleton" aria-hidden="true"></li>\'' in SEARCH)
check("chrome.js: countResults 가 [data-search-status] 를 읽는다",
      'var status = document.querySelector("[data-search-status]");' in CHROME)
check("chrome.js: 로딩·로드 실패(status 노출) 중 results = -1(unknown)",
      "if (status && status.hidden === false) return -1;" in CHROME)
check("chrome.js: li.quick-skeleton 이 남아 있으면 결과 아님(-1)",
      'list.querySelectorAll(".quick-skeleton")' in CHROME
      and "if (skeletons && skeletons.length) return -1;" in CHROME)
check("chrome.js: 결과는 role=\"option\" 항목만 센다",
      "list.querySelectorAll('li[role=\"option\"]')" in CHROME)
# 112-A(PR #195) 정적 토큰 유지 — 문구·구조 변경으로 #195 테스트를 깨지 않는다.
for token, label in [
    ('document.querySelector("[data-search-results]")', "첫 [data-search-results] 조회"),
    ('document.querySelector("[data-search-empty]")', "첫 [data-search-empty] 조회"),
    ("if (!list || !list.children) return -1;", "목록 없으면 -1"),
    ("if (empty && empty.hidden === false) return 0;", "empty 표시 중이면 0"),
    ("return list.children.length;", "fallback 목록 자식 수"),
]:
    check("chrome.js 112-A 토큰 유지: " + label, token in CHROME)

HARNESS_PRELUDE = r"""
var __store = {};
var window = globalThis;
window.localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; },
  setItem: function (k, v) { __store[k] = String(v); },
  removeItem: function (k) { delete __store[k]; }
};
var navigator = { doNotTrack: null, globalPrivacyControl: false };
window.navigator = navigator;
window.addEventListener = function () {};
var __seq = 0, __timers = [], __cancelled = {};
var setTimeout = function (fn) { __seq += 1; __timers.push({ id: __seq, fn: fn }); return __seq; };
var clearTimeout = function (id) { __cancelled[id] = true; };
var __flush = function () {
  var guard = 0;
  while (__timers.length && guard < 10) {
    guard += 1;
    var list = __timers; __timers = [];
    for (var i = 0; i < list.length; i += 1) {
      if (!__cancelled[list[i].id]) list[i].fn();
    }
  }
};
function __cls() {
  return { _c: {}, add: function (c) { this._c[c] = true; }, remove: function (c) { delete this._c[c]; },
    toggle: function (c, on) { if (on === undefined) on = !this._c[c]; if (on) this._c[c] = true; else delete this._c[c]; return !!this._c[c]; },
    contains: function (c) { return !!this._c[c]; } };
}
function __mkLi(cls, role) {
  var li = {
    tagName: "LI", className: cls || "", id: "", textContent: "", hidden: false, _attrs: {},
    classList: __cls(),
    setAttribute: function (k, v) { this._attrs[k] = String(v); if (k === "role") this.attr_role = String(v); },
    getAttribute: function (k) { return this._attrs[k] === undefined ? null : this._attrs[k]; },
    addEventListener: function () {}, querySelector: function () { return null; },
    scrollIntoView: function () {}
  };
  li.attr_role = role || null;
  Object.defineProperty(li, "innerHTML", {
    get: function () { return this._html || ""; },
    set: function (v) { this._html = v; }
  });
  return li;
}
function __mkEl(id, value) {
  var el = {
    id: id, value: value === undefined ? "" : value, tagName: "DIV", textContent: "", className: "",
    hidden: false, style: {}, children: [], checked: false, _attrs: {},
    addEventListener: function (type, fn) { (el._h = el._h || {})[type] = fn; },
    appendChild: function (c) { el.children.push(c); return c; },
    setAttribute: function (k, v) { el._attrs[k] = String(v); el["attr_" + k] = String(v); },
    getAttribute: function (k) { return el._attrs[k] === undefined ? null : el._attrs[k]; },
    hasAttribute: function (k) { return el._attrs[k] !== undefined; },
    removeAttribute: function (k) { delete el._attrs[k]; },
    querySelector: function () { return null; },
    scrollIntoView: function () {}, focus: function () {},
    classList: __cls()
  };
  Object.defineProperty(el, "innerHTML", {
    get: function () { return el._html || ""; },
    set: function (v) { el._html = v; el.children = []; }
  });
  return el;
}
var input = __mkEl("q-inline", ""); input.tagName = "INPUT"; input.setAttribute("data-search-input", "");
var panel = __mkEl("panel", ""); panel.hidden = true;
var chips = __mkEl("chips", ""); chips.hidden = true;
var status = __mkEl("status", ""); status.hidden = true; status.textContent = "검색 목록을 불러오는 중…";
var empty = __mkEl("empty", ""); empty.hidden = true; empty.textContent = "일치하는 게임·페이지가 없습니다.";
var clearBtn = __mkEl("clear", ""); clearBtn.hidden = true;
var filters = __mkEl("filters", ""); filters.hidden = true;
var list = {
  tagName: "UL", className: "", hidden: false, children: [], _html: "", _attrs: {},
  appendChild: function (c) { this.children.push(c); return c; },
  addEventListener: function () {},
  setAttribute: function (k, v) { this._attrs[k] = String(v); },
  getAttribute: function (k) { return this._attrs[k] === undefined ? null : this._attrs[k]; },
  querySelector: function () { return null; },
  querySelectorAll: function (sel) {
    if (sel === ".quick-skeleton") return this.children.filter(function (c) { return c.className === "quick-skeleton"; });
    if (sel === 'li[role="option"]') return this.children.filter(function (c) { return c.attr_role === "option"; });
    return [];
  }
};
Object.defineProperty(list, "innerHTML", {
  get: function () { return this._html; },
  set: function (v) {
    this._html = String(v); this.children = [];
    var parts = this._html.split('<li class="quick-skeleton"');
    for (var i = 1; i < parts.length; i += 1) this.children.push(__mkLi("quick-skeleton", null));
  }
});
var root = __mkEl("root", "");
root.getAttribute = function (k) {
  if (k === "data-popular") return "롤 증바람|포켓몬 상성";
  if (k === "data-label-recent") return "최근 검색어";
  if (k === "data-label-popular") return "인기 검색어";
  if (k === "data-label-clear") return "전체 지우기";
  if (k === "data-label-tip") return "초성도 됩니다";
  if (k === "data-label-empty-tools") return "인기 도구";
  if (k === "data-label-report") return "찾는 정보가 없나요? 제보·문의하기";
  if (k === "data-report-url") return "/ko/contact/";
  return null;
};
root.contains = function () { return true; };
root.querySelector = function (sel) {
  return { "[data-search-input]": input, "[data-search-panel]": panel, "[data-search-results]": list,
    "[data-search-chips]": chips, "[data-search-status]": status, "[data-search-empty]": empty,
    "[data-search-clear]": clearBtn, "[data-search-filters]": filters }[sel] || null;
};
var __handlers = {};
var document = {
  documentElement: { getAttribute: function (n) { return n === "lang" ? "ko" : null; } },
  body: { hasAttribute: function (n) { return n === "data-page"; },
    getAttribute: function (n) { return n === "data-page" ? "hub" : (n === "data-lang" ? "ko" : null); } },
  referrer: "",
  addEventListener: function (type, fn) { (__handlers[type] = __handlers[type] || []).push(fn); },
  querySelector: function (sel) {
    if (sel === "[data-search-results]") return list;
    if (sel === "[data-search-empty]") return empty;
    if (sel === "[data-search-status]") return status;
    if (sel === "[data-search-input]") return input;
    return null;
  },
  querySelectorAll: function (sel) { return sel === "[data-search-box]" ? [root] : []; },
  createElement: function (tag) { return __mkLi("", null); }
};
var __fire = function (type, ev) {
  var hs = __handlers[type] || [];
  for (var i = 0; i < hs.length; i += 1) hs[i](ev);
};
var location = { pathname: "/ko/", search: "", hash: "", host: "goldmir-95.github.io",
  href: "https://goldmir-95.github.io/ko/" };
var __ENTRIES = __ENTRY_DATA__;
var __FETCH_MODE = "__FETCH_MODE__";
window.fetch = function () {
  if (__FETCH_MODE === "fail") return Promise.reject(new Error("offline"));
  return Promise.resolve({ ok: true, json: function () { return Promise.resolve({ entries: __ENTRIES }); } });
};
"""


def new_ctx(entries, fetch_mode="ok"):
    import quickjs
    prelude = HARNESS_PRELUDE.replace("__ENTRY_DATA__", json.dumps(entries, ensure_ascii=False)) \
        .replace("__FETCH_MODE__", fetch_mode)
    ctx = quickjs.Context()
    ctx.eval(prelude)
    ctx.eval(CHROME)
    ctx.eval(SEARCH)
    return ctx


def sweep(ctx, n=60):
    for _ in range(n):
        if not ctx.execute_pending_job():
            break


def search_events(ctx):
    raw = ctx.eval('JSON.stringify((window.NEXA_ANALYTICS.read().events || []).filter('
                   'function (e) { return e.e === "search" || e.e === "search_no_result"; }))')
    return json.loads(raw or "[]")


def searches_summary(ctx):
    return json.loads(ctx.eval("JSON.stringify(window.NEXA_ANALYTICS.summary().searches)"))


def type_query(ctx, q):
    """search.js input(40ms) + chrome.js input(800ms) 타이머를 함께 큐에 넣고 전부 실행."""
    ctx.eval("input.value = %s; input._h.input(); __fire('input', { target: input }); __flush();"
             % json.dumps(q, ensure_ascii=False))


ENTRIES = [
    {"kind": "tool", "lang": "ko", "slug": "lol", "cat": "tool", "title": "증바람 3택 비교기",
     "sub": "리그 오브 레전드", "url": "/lol/#tab-mayhem", "badge": "도구", "keys": "증바람 롤 lol"},
    {"kind": "game", "lang": "ko", "slug": "lol", "cat": "game", "title": "리그 오브 레전드",
     "sub": "게임", "url": "/lol/", "badge": "게임", "keys": "롤 lol 증바람"},
]

# --- 2a. 로딩 중(색인 미도착): 스켈레톤 3개가 있어도 results 는 3 이 아니라 -1(unknown) ---
ctx = new_ctx(ENTRIES)
type_query(ctx, "없는검색어abc")
skel_state = ctx.eval("JSON.stringify({status: status.hidden, empty: empty.hidden, "
                      "skel: list.querySelectorAll('.quick-skeleton').length, kids: list.children.length})")
skel_state = json.loads(skel_state)
ev = search_events(ctx)
ss = searches_summary(ctx)
check("로딩 중: search.js 가 스켈레톤 3개·로딩 상태를 실제로 표시",
      skel_state["skel"] == 3 and skel_state["status"] is False and skel_state["empty"] is True,
      str(skel_state))
check("로딩 중: 기록된 results 는 3 이 아닌 -1(unknown)",
      len(ev) == 1 and ev[-1]["results"] == -1, str(ev[-1] if ev else None))
check("로딩 중: 0건 과소집계 없음 — searches.empty 0·total 1",
      ss["total"] == 1 and ss["empty"] == 0, str(ss))
check("로딩 중: 0건 이벤트(search_no_result)로 새지 않음(unknown 은 별도 -1)",
      ev and ev[-1]["e"] == "search")

# 색인 도착 → 무결과 렌더 → 이제 0건으로 정확히 셈
sweep(ctx)
after = json.loads(ctx.eval("JSON.stringify({status: status.hidden, empty: empty.hidden, kids: list.children.length})"))
check("색인 도착 후: 무결과 렌더(스켈레톤 제거·empty 표시)", after == {"status": True, "empty": False, "kids": 0}, str(after))
type_query(ctx, "또다른없는검색어xyz")
ev = search_events(ctx)
ss = searches_summary(ctx)
check("로드 완료 0건: results 0 · search_no_result · searches.empty 1",
      len(ev) == 2 and ev[-1]["e"] == "search_no_result" and ev[-1]["results"] == 0
      and ss["total"] == 2 and ss["empty"] == 1, str(ev[-1]) + " " + str(ss))

# 결과가 있는 검색: N건 그대로
type_query(ctx, "증바람")
ev = search_events(ctx)
ss = searches_summary(ctx)
n_items = ctx.eval("list.children.length")
check("로드 완료 N건: results == role=option 항목 수",
      ev[-1]["results"] == n_items and n_items >= 1 and ev[-1]["e"] == "search" and ss["empty"] == 1,
      "results=%r kids=%r" % (ev[-1]["results"], n_items))

# --- 2b. 로드 실패: status(alert) 노출 + 스켈레톤 3개 잔존 → 3 이 아니라 -1 ---
ctx = new_ctx(ENTRIES, fetch_mode="fail")
type_query(ctx, "실패검색어")
sweep(ctx)
fail_state = json.loads(ctx.eval("JSON.stringify({status: status.hidden, role: status.getAttribute('role'), "
                                 "skel: list.querySelectorAll('.quick-skeleton').length})"))
ev = search_events(ctx)
check("로드 실패: alert 상태·스켈레톤 잔존", fail_state["status"] is False and fail_state["skel"] == 3
      and fail_state["role"] == "alert", str(fail_state))
check("로드 실패: 첫 기록 results -1(3 아님)", len(ev) == 1 and ev[-1]["results"] == -1, str(ev[-1] if ev else None))
ctx.eval("input.value = '실패후엔터'; __fire('keydown', { key: 'Enter', target: input });")
ev = search_events(ctx)
check("로드 실패 후 Enter(즉시 기록): results -1(스켈레톤 3 아님)",
      len(ev) == 2 and ev[-1]["results"] == -1, str(ev[-1] if ev else None))

# --- 2c. 상태 요소 없이 스켈레톤만 남은 경우(방어): -1 ---
ctx = new_ctx(ENTRIES)
ctx.eval('document.querySelector = (function (orig) { return function (sel) { '
         'if (sel === "[data-search-status]") return null; return orig(sel); }; })(document.querySelector);')
type_query(ctx, "상태없음검색어")
ev = search_events(ctx)
check("status 요소 없음 + 스켈레톤 3: 스켈레톤을 결과로 세지 않고 -1",
      len(ev) == 1 and ev[-1]["results"] == -1, str(ev[-1] if ev else None))

# --- 2d. 이전 형식 목(mock) 호환: querySelectorAll 없는 목록은 children.length 그대로 ---
MOCK_PRELUDE = r"""
var __store = {};
var window = globalThis;
window.localStorage = {
  getItem: function (k) { return __store[k] === undefined ? null : __store[k]; },
  setItem: function (k, v) { __store[k] = String(v); }, removeItem: function (k) { delete __store[k]; }
};
var __timers = [];
var setTimeout = function (fn) { __timers.push(fn); return __timers.length; };
var clearTimeout = function () {};
var __flush = function () { var l = __timers; __timers = []; l.forEach(function (f) { f(); }); };
var __handlers = {};
var document = {
  body: { hasAttribute: function (n) { return n === "data-page"; },
    getAttribute: function (n) { return n === "data-page" ? "hub" : null; } },
  documentElement: { getAttribute: function () { return "ko"; } },
  referrer: "",
  querySelector: function (sel) {
    if (sel === "[data-search-results]") return { children: { length: 2 } };
    if (sel === "[data-search-empty]") return { hidden: true };
    if (sel === "[data-search-input]") return { value: "" };
    return null;
  },
  querySelectorAll: function () { return []; },
  addEventListener: function (type, fn) { __handlers[type] = fn; }
};
var location = { pathname: "/ko/", hash: "", host: "goldmir-95.github.io" };
"""
import quickjs  # noqa: E402

mctx = quickjs.Context()
mctx.eval(MOCK_PRELUDE)
mctx.eval(CHROME)
mctx.eval('__handlers.input({ target: { hasAttribute: function (n) { return n === "data-search-input"; }, '
          'value: "포켓몬" } }); __flush();')
mev = search_events(mctx)
check("구형 목(children.length 전용·status 없음): results 2 그대로(하위 호환)",
      len(mev) == 1 and mev[-1]["results"] == 2, str(mev[-1] if mev else None))


# ============================================================================ 3. 문서·109a 패치
check("문서 존재(docs/114a-followup-fixes.md)", DOC_PATH.exists() and len(DOC_TEXT) > 3000,
      "len=%d" % len(DOC_TEXT))
check("문서: 충돌 표식 없음", "<<<<<<<" not in DOC_TEXT and ">>>>>>>" not in DOC_TEXT)
for token, label in [
    ("원신 허브", "원신 허브"), ("스타레일 허브", "스타레일 허브"),
    ("7.3", "7.3"), ("4.8", "4.8"), ("TFT", "TFT"), ("#194", "PR #194"),
    ("quick-skeleton", "quick-skeleton"), ("countResults", "countResults"),
    ("[data-search-status]", "data-search-status"), ('role="option"', 'role="option"'),
    ("tests/109a/test_109a_readiness.py", "109-A 테스트 경로"),
    ("241~242행", "241~242행"),
    ("131 passed · 1 failed", "적용 전 131 passed · 1 failed"),
    ("132 passed · 0 failed", "적용 후 132 passed · 0 failed"),
    ("#185", "#185"), ("#187", "#187"), ("#195", "#195"), ("#196", "#196"), ("#198", "#198"),
    ("#197", "#197"), ("병합 순서", "병합 순서"), ("merge-tree", "merge-tree"),
    ("충돌 0", "충돌 0"), ("work/114a-merge-check", "임시 워크트리"),
]:
    check("문서: " + label, token in DOC_TEXT)

check("문서: 109-A 정확한 패치 diff(old: not any → new: all)",
      "not any(tok in json.dumps(entries, ensure_ascii=False) for tok in (\"ㅅㅂㅍㄹㅅ\", \"ㅈㅂㄹ\", \"10M1NTRNR\"))" in DOC_TEXT
      and "all(tok in json.dumps(entries, ensure_ascii=False) for tok in (\"ㅅㅂㅍㄹㅅ\", \"ㅈㅂㄹ\", \"10M1NTRNR\"))" in DOC_TEXT
      and "110-A 로 반영됨" in DOC_TEXT)
check("문서: source 에 tests/109a 파일 없음 기록", "source" in DOC_TEXT and "없" in DOC_TEXT)
check("문서: 109a 새로 만들지 않음 기록", "만들지 않" in DOC_TEXT)

# 문서에 "source 에 tests/109a 없음 → 새로 만들지 않음" 기록 확인 (파일 존재 여부는 #190/#196 병합 상태에 따라 달라지므로 검사하지 않는다)
check("문서: 본 브랜치 변경 파일 요약",
      "site/extra/feed/index.html" in DOC_TEXT and "site/static/js/chrome.js" in DOC_TEXT)

print(f"\n[114-A followup] {passed} passed · {failed} failed · {skipped} skipped")
if failed:
    sys.exit(1)
print("[114-A followup] 통과 — /feed/ 배지 · 스켈레톤 results · 109a 패치 문서 OK")
