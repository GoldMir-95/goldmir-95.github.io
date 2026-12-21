"""035-E 공용 테스트 하네스 — 실제 페이지 인라인 스크립트를 QuickJS 가짜 DOM 위에서 실행합니다.

- 고정 시각(__FIXED_NOW)과 수동 타이머 큐(setTimeout/clearTimeout)를 제공해
  ‘페이지를 열어둔 채 만료 시각이 지나는’ 상황을 실시간 대기 없이 재현합니다.
- localStorage 쓰기/되읽음 실패를 주입할 수 있습니다(저장 실패 보호 검증).
- 문서·창 이벤트 핸들러를 모아 두고 직접 발화합니다(__fireVisibility, __fireWin).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import quickjs
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: python3 -m pip install -r tests/requirements-dev.txt")

ROOT = Path(__file__).resolve().parents[2]
PAGES = {
    "codes": ROOT / "site" / "extra" / "codes" / "index.html",
    "feed": ROOT / "site" / "extra" / "feed" / "index.html",
    "calendar": ROOT / "site" / "extra" / "calendar" / "index.html",
    "my": ROOT / "site" / "extra" / "my" / "index.html",
}
SHARED_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
SYNC_JS = ROOT / "site" / "static" / "js" / "nexa-sync.js"
FEED_JS = ROOT / "site" / "static" / "js" / "nexa-feed-data.js"


def inline_script(path: Path) -> str:
    html = path.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    picked = [s for s in scripts if "(function ()" in s]
    if len(picked) != 1:
        raise SystemExit(f"{path}: 인라인 스크립트 1개를 찾을 수 없습니다 (발견 {len(picked)})")
    return (picked[0].replace("{{BASE}}", "").replace("{{ORIGIN}}", "https://example.com")
            .replace("{{BUILD_ID}}", "test"))


# 공용 가짜 DOM + 가짜 시계 + 타이머 큐 + localStorage
PRELUDE = r"""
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

var __TZ = "Asia/Seoul";
var WD_KO = ["일", "월", "화", "수", "목", "금", "토"];
var Intl = {
  DateTimeFormat: function (locale, opts) {
    opts = opts || {};
    function shifted(date) { return new __RealDate(date.getTime() + 9 * 3600000); }
    function p2(n) { return (n < 10 ? "0" : "") + n; }
    this.format = function (date) {
      var k = shifted(date);
      if (opts.timeZoneName) return "GMT+9";
      if (opts.weekday && opts.month && opts.day) return (k.getUTCMonth() + 1) + "월 " + k.getUTCDate() + "일 " + WD_KO[k.getUTCDay()];
      if (opts.weekday) return WD_KO[k.getUTCDay()];
      if (opts.month && opts.day && opts.year) return k.getUTCFullYear() + "-" + p2(k.getUTCMonth() + 1) + "-" + p2(k.getUTCDate());
      if (opts.hour) return p2(k.getUTCHours()) + ":" + p2(k.getUTCMinutes());
      return k.getUTCFullYear() + "-" + p2(k.getUTCMonth() + 1) + "-" + p2(k.getUTCDate());
    };
    this.formatToParts = function (date) {
      var k = shifted(date);
      return [
        { type: "year", value: String(k.getUTCFullYear()) },
        { type: "month", value: p2(k.getUTCMonth() + 1) },
        { type: "day", value: p2(k.getUTCDate()) },
        { type: "hour", value: p2(k.getUTCHours()) },
        { type: "minute", value: p2(k.getUTCMinutes()) }
      ];
    };
    this.resolvedOptions = function () { return { timeZone: opts.timeZone || "Asia/Seoul" }; };
  },
  NumberFormat: function () { this.format = function (n) { return String(n); }; }
};

/* ---- 타이머 큐 (실시간 대기 없이 만료 경계를 지나보냄) ---- */
var __timers = [];
var __timerSeq = 0;
function __setTimeout(fn, delay) {
  delay = Number(delay) || 0;
  __timerSeq += 1;
  __timers.push({ id: __timerSeq, fn: fn, delay: delay, at: __FIXED_NOW + Math.max(0, delay) });
  return __timerSeq;
}
function __clearTimeout(id) {
  for (var i = 0; i < __timers.length; i++) {
    if (__timers[i].id === id) { __timers.splice(i, 1); return; }
  }
}
function __pendingTimers() {
  return __timers.map(function (t) { return { id: t.id, delay: t.delay, at: t.at }; })
    .sort(function (a, b) { return a.at - b.at; });
}
function __setNow(ms) { __FIXED_NOW = ms; }
/* 현재 시각을 ms 로 옮기고, 그때까지 예정된 타이머를 시간순으로 한 번씩 실행합니다. */
function __advanceTo(ms) {
  var guard = 0;
  while (guard < 20) {
    guard += 1;
    var due = null;
    for (var i = 0; i < __timers.length; i++) {
      var t = __timers[i];
      if (t.at <= ms && (due === null || t.at < due.at || (t.at === due.at && t.id < due.id))) due = t;
    }
    if (!due) break;
    for (var j = 0; j < __timers.length; j++) if (__timers[j].id === due.id) { __timers.splice(j, 1); break; }
    __FIXED_NOW = Math.max(__FIXED_NOW, due.at);
    due.fn();
  }
  __FIXED_NOW = ms;
}

/* ---- 가짜 DOM ---- */
var __els = {};
function __mkEl(id) {
  var el = {
    id: id, value: "", textContent: "", innerHTML: "", hidden: false, checked: false, disabled: false,
    style: {}, dataset: {}, _a: {}, _h: {}, tagName: "DIV", className: "",
    classList: {
      _c: {},
      add: function (c) { this._c[c] = true; },
      remove: function (c) { delete this._c[c]; },
      toggle: function (c, on) { if (on === undefined) on = !this._c[c]; if (on) this._c[c] = true; else delete this._c[c]; return !!this._c[c]; },
      contains: function (c) { return !!this._c[c]; }
    },
    addEventListener: function (t, fn) { (this._h[t] = this._h[t] || []).push(fn); },
    setAttribute: function (k, v) { this._a[k] = String(v); },
    getAttribute: function (k) { return this._a[k] === undefined ? null : this._a[k]; },
    hasAttribute: function (k) { return this._a[k] !== undefined; },
    querySelector: function () { return null; },
    querySelectorAll: function (sel) {
      if (sel === ".co-chip" && String(id).indexOf("chips-") === 0) return __chipsOf(this);
      if (sel === ".gbtn" || sel === "input") return __qsa(this, sel);
      if (sel === "article.fd") {
        var mm = String(this.innerHTML || "").match(/<article class="fd/g);
        return mm ? new Array(mm.length) : [];
      }
      return [];
    },
    appendChild: function (c) { return c; }, removeChild: function (c) { return c; },
    insertBefore: function (c) { return c; },
    closest: function () { return null; },
    focus: function () {}, select: function () {}, scrollIntoView: function () {},
    getContext: function () { return null; }, setProperty: function () {}, removeProperty: function () {}
  };
  __els[id] = el;
  return el;
}
function __attr(tag, name) { var m = new RegExp(name + '="([^"]*)"').exec(tag); return m ? m[1] : null; }
function __qsa(el, sel) {
  var html = String(el.innerHTML || "");
  var key = sel + "\n" + html;
  if (el._stubKey === key) return el._stubs;
  var out = [], re, m;
  if (sel === ".gbtn") {
    re = /<button[^>]*class="gbtn[^"]*"[^>]*>/g;
    while ((m = re.exec(html))) {
      (function (tag) {
        var g = __attr(tag, "data-g");
        var st = { _g: g, _h: {},
          getAttribute: function (k) { return k === "data-g" ? g : null; },
          hasAttribute: function () { return false; },
          addEventListener: function (t, fn) { (st._h[t] = st._h[t] || []).push(fn); },
          click: function () { (st._h.click || []).forEach(function (fn) { fn(); }); } };
        out.push(st);
      })(m[0]);
    }
  } else if (sel === "input") {
    re = /<input[^>]*>/g;
    while ((m = re.exec(html))) {
      (function (tag) {
        var g = __attr(tag, "data-game");
        var st = { _g: g, checked: /\bchecked\b/.test(tag), _h: {},
          getAttribute: function (k) { return k === "data-game" ? g : null; },
          hasAttribute: function () { return false; },
          addEventListener: function (t, fn) { (st._h[t] = st._h[t] || []).push(fn); } };
        out.push(st);
      })(m[0]);
    }
  }
  el._stubKey = key;
  el._stubs = out;
  return out;
}
function __calChecked() {
  return document.getElementById("game-checks").querySelectorAll("input")
    .filter(function (s) { return s.checked; }).map(function (s) { return s._g; });
}
function __calToggle(game) {
  var inputs = document.getElementById("game-checks").querySelectorAll("input");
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
  var btns = document.getElementById("filter-list").querySelectorAll(".gbtn");
  for (var i = 0; i < btns.length; i++) {
    if (btns[i]._g === game) { btns[i].click(); return true; }
  }
  return false;
}
function __chipStubs(el) {
  var html = el.innerHTML || "";
  var re = /<button[^>]*>/g, m, out = [];
  function attr(tag, name) { var a = new RegExp(name + '="([^"]*)"').exec(tag); return a ? a[1] : null; }
  while ((m = re.exec(html))) {
    (function (tag) {
      var game = attr(tag, "data-game"), fav = attr(tag, "data-fav-filter");
      if (!game && !fav) return;
      out.push({ _game: game, _fav: fav, _h: {},
        getAttribute: function (k) { return k === "data-game" ? game : (k === "data-fav-filter" ? fav : null); },
        hasAttribute: function () { return false; },
        addEventListener: function (type, fn) { this._h[type] = fn; },
        click: function () { if (this._h.click) this._h.click(); } });
    })(m[0]);
  }
  return out;
}
function __chipsOf(el) {
  var key = el.innerHTML || "";
  if (!el._chipCache || el._chipKey !== key) { el._chipCache = __chipStubs(el); el._chipKey = key; }
  return el._chipCache;
}
function __chipClick(boxId, game) {
  var el = __els[boxId]; if (!el) return false;
  var chips = __chipsOf(el);
  for (var i = 0; i < chips.length; i++) if (chips[i]._game === game) { chips[i].click(); return true; }
  return false;
}
function __favClick(boxId) {
  var el = __els[boxId]; if (!el) return false;
  var chips = __chipsOf(el);
  for (var i = 0; i < chips.length; i++) if (chips[i]._fav) { chips[i].click(); return true; }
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

/* ---- localStorage (실패 주입 포함) ---- */
var __storageData = __STORAGE_DATA__;
var __failSet = {};       /* key -> true 이면 setItem 이 예외 */
var __mismatchSet = {};   /* key -> true 이면 저장 후 되읽음 값이 달라짐 */
var __failGet = {};
var window = globalThis;
window.localStorage = {
  _d: __storageData,
  getItem: function (k) {
    if (__failGet[k]) throw new Error("get blocked");
    return this._d[k] === undefined ? null : this._d[k];
  },
  setItem: function (k, v) {
    if (__failSet[k]) throw new Error("quota exceeded");
    this._d[k] = __mismatchSet[k] ? String(v) + "__mismatch" : String(v);
  },
  removeItem: function (k) {
    if (__failSet[k]) throw new Error("quota exceeded");
    delete this._d[k];
  }
};
window.location = { hash: "" };
window.history = { replaceState: function () {}, pushState: function () {} };
window.addEventListener = function (type, fn) { (window["_h_" + type] = window["_h_" + type] || []).push(fn); };
window.setTimeout = __setTimeout;
window.clearTimeout = __clearTimeout;
window.setInterval = function () { return 0; };
window.clearInterval = function () {};
window.requestAnimationFrame = function () { return 0; };
window.confirm = function () { return false; };
window.alert = function () {};
window.scrollTo = function () {};
window.navigator = { clipboard: null, language: "ko-KR" };
window.matchMedia = function () { return { matches: false, addEventListener: function () {}, addListener: function () {} }; };
var navigator = window.navigator;
window.__syncCallbacks = [];
window.dispatchEvent = function () { return true; };
window.NexaSync = {
  on: function (keys, fn) { window.__syncCallbacks.push({ keys: keys, fn: fn }); return function () {}; },
  emit: function (key) {
    window.__syncCallbacks.forEach(function (cb) { if (!cb.keys || cb.keys.indexOf(key) > -1) cb.fn(); });
    return true;
  }
};

function __fireWin(type) {
  var handlers = window["_h_" + type] || [];
  for (var i = 0; i < handlers.length; i++) handlers[i]({});
}
function __fireVisibility(state) {
  document.visibilityState = state || "visible";
  document.hidden = (state === "hidden");
  var handlers = __docHandlers.visibilitychange || [];
  for (var i = 0; i < handlers.length; i++) handlers[i]({});
  document.hidden = false;
}
function __fireDoc(type, ev) {
  var handlers = __docHandlers[type] || [];
  for (var i = 0; i < handlers.length; i++) handlers[i](ev || {});
}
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


def new_ctx(now_ms: int, storage: dict | None = None, shared: bool = True) -> "quickjs.Context":
    import json as _json
    ctx = quickjs.Context()
    prelude = PRELUDE.replace("__FIXED_NOW_ARG__", str(int(now_ms)))
    prelude = prelude.replace("__STORAGE_DATA__", _json.dumps(storage or {}, ensure_ascii=False))
    ctx.eval(prelude)
    if shared:
        ctx.eval(SHARED_JS.read_text(encoding="utf-8"))
    return ctx


def codes_ctx(now_ms: int, storage: dict | None = None, with_sync: bool = False):
    """코드 센터 페이지 — 공용 데이터 + (선택) nexa-sync + 인라인 스크립트."""
    ctx = new_ctx(now_ms, storage, shared=True)
    if with_sync:
        ctx.eval(SYNC_JS.read_text(encoding="utf-8"))
    ctx.eval(inline_script(PAGES["codes"]))
    return ctx


def feed_ctx(now_ms: int, storage: dict | None = None, with_sync: bool = False):
    ctx = new_ctx(now_ms, storage, shared=False)
    ctx.eval(FEED_JS.read_text(encoding="utf-8"))
    if with_sync:
        ctx.eval(SYNC_JS.read_text(encoding="utf-8"))
    ctx.eval(inline_script(PAGES["feed"]))
    return ctx


def calendar_ctx(now_ms: int, storage: dict | None = None, with_sync: bool = False):
    ctx = new_ctx(now_ms, storage, shared=False)
    if with_sync:
        ctx.eval(SYNC_JS.read_text(encoding="utf-8"))
    ctx.eval(inline_script(PAGES["calendar"]))
    return ctx


# ---- 공용 JS 결과 도우미 (코드센터) ----
CODES_HELPERS = r"""
function __els2(id) { return __els[id] || { textContent: "", innerHTML: "", hidden: false, style: {} }; }
function __html(id) { return String(__els2(id).innerHTML); }
function __text(id) { return String(__els2(id).textContent); }
function __cards(id) { var m = __html(id).match(/<li class="co/g); return m ? m.length : 0; }
function __occ(hay, needle) {
  var n = 0, i = 0;
  while ((i = String(hay).indexOf(needle, i)) > -1) { n += 1; i += needle.length; }
  return n;
}
function __idCards(id, uid) { return __occ(__html(id), 'data-id="' + uid + '"'); }
function __chip(boxId, game) {
  var re = new RegExp('data-game="' + game + '"[^>]*>[^<]*<small>(\\d+)</small>');
  var m = re.exec(__html(boxId));
  return m ? Number(m[1]) : null;
}
function __tabN(id) { return Number(__text(id)); }
"""
