"""업무 034-E 공용 QuickJS 하네스 — calendar / feed / my 실제 인라인 스크립트를 가짜 DOM에서 실행합니다.

수정 전/후 비교를 위해 검사 대상 저장소 루트를 환경변수 NEXA_ROOT 로 바꿀 수 있습니다.
    NEXA_ROOT=/path/to/base python3 tests/034e/verify_multiday_034e.py
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys
from datetime import datetime, timedelta, timezone

try:
    import quickjs  # noqa: F401
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: python3 -m pip install -r tests/requirements-dev.txt")

ROOT = pathlib.Path(os.environ.get("NEXA_ROOT") or pathlib.Path(__file__).resolve().parents[2])
KST = timezone(timedelta(hours=9))


def kst_ms(y: int, mo: int, d: int, h: int = 0, mi: int = 0, s: int = 0) -> int:
    return int(datetime(y, mo, d, h, mi, s, tzinfo=KST).timestamp() * 1000)


# 가짜 DOM · 고정 시계 · KST Intl. (기존 029a / 034a 하네스와 같은 방식)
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

var __els = {};
var __winHandlers = {};
var __docHandlers = {};
function __pad(n) { return (n < 10 ? "0" : "") + n; }
var WD_KO = ["일", "월", "화", "수", "목", "금", "토"];
var WD_EN = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

var Intl = {
  DateTimeFormat: function (locale, opts) {
    opts = opts || {};
    function shifted(date) { return new __RealDate(date.getTime() + 9 * 3600000); }
    this.format = function (date) {
      var k = shifted(date);
      if (opts.weekday && opts.month && opts.day) {
        return (k.getUTCMonth() + 1) + "월 " + k.getUTCDate() + "일 " + WD_KO[k.getUTCDay()];
      }
      if (opts.weekday) return (String(locale || "").indexOf("en") === 0) ? WD_EN[k.getUTCDay()] : WD_KO[k.getUTCDay()];
      if (opts.hour) return __pad(k.getUTCHours()) + ":" + __pad(k.getUTCMinutes());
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
function __mkStub(attrs) {
  var st = { _a: attrs, _h: {} };
  st.getAttribute = function (k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? String(attrs[k]) : null; };
  st.hasAttribute = function (k) { return Object.prototype.hasOwnProperty.call(attrs, k); };
  st.setAttribute = function (k, v) { attrs[k] = String(v); };
  st.addEventListener = function (t, fn) { (st._h[t] = st._h[t] || []).push(fn); };
  st.click = function () { (st._h.click || []).forEach(function (fn) { fn({ target: st, preventDefault: function () {} }); }); };
  return st;
}
function __qsa(el, sel) {
  var html = String(el.innerHTML || "");
  var key = sel + "\n" + html;
  if (el._stubKey === key) return el._stubs;
  var out = [];
  var re, m;
  if (sel === ".cal-cell") {
    re = /<button[^>]*class="cal-cell[^"]*"[^>]*>/g;
    while ((m = re.exec(html))) out.push(__mkStub({ "data-key": __attr(m[0], "data-key") }));
  } else if (sel === ".gbtn") {
    re = /<button[^>]*class="gbtn[^"]*"[^>]*>/g;
    while ((m = re.exec(html))) out.push(__mkStub({ "data-g": __attr(m[0], "data-g") }));
  } else if (sel === "input") {
    re = /<input[^>]*>/g;
    while ((m = re.exec(html))) {
      var st = __mkStub({ "data-game": __attr(m[0], "data-game") });
      st.checked = /\bchecked\b/.test(m[0]);
      out.push(st);
    }
  } else if (sel === "article.fd") {
    re = /<article class="fd/g;
    while ((m = re.exec(html))) out.push(__mkStub({}));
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
  body: {
    hasAttribute: function () { return false; },
    appendChild: function () {}, removeChild: function () {},
    getAttribute: function () { return null; }
  },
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
  _getThrows: false,
  _setThrows: false,
  getItem: function (k) { if (this._getThrows) throw new Error("blocked"); return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { if (this._setThrows) throw new Error("quota"); this._d[k] = String(v); },
  removeItem: function (k) { delete this._d[k]; }
};
window.location = { hash: "", pathname: "/my/", host: "localhost" };
window.history = { replaceState: function () {}, pushState: function () {} };
window.addEventListener = function (t, fn) { (__winHandlers[t] = __winHandlers[t] || []).push(fn); };
window.setTimeout = function () { return 0; };
window.clearTimeout = function () {};
window.setInterval = function () { return 0; };
window.clearInterval = function () {};
window.matchMedia = function () { return { matches: false, addEventListener: function () {}, addListener: function () {} }; };
window.scrollTo = function () {};
window.navigator = { clipboard: null, language: "ko-KR" };
window.confirm = function () { return true; };
window.alert = function () {};
window.__syncCallbacks = [];
window.dispatchEvent = function () { return true; };
window.NexaSync = {
  on: function (keys, fn) { window.__syncCallbacks.push({ keys: keys, fn: fn }); return function () {}; },
  emit: function () { return true; }
};
var navigator = window.navigator;

/* ---- 조작 도우미 ---- */
function __calCellKeys() {
  return __qsa(document.getElementById("cal-grid"), ".cal-cell").map(function (s) { return s._a["data-key"]; });
}
function __calClickCell(key) {
  var cells = __qsa(document.getElementById("cal-grid"), ".cal-cell");
  for (var i = 0; i < cells.length; i++) if (cells[i]._a["data-key"] === key) { cells[i].click(); return true; }
  return false;
}
function __calToggle(game) {
  var inputs = __qsa(document.getElementById("game-checks"), "input");
  for (var i = 0; i < inputs.length; i++) {
    if (inputs[i]._a["data-game"] === game) {
      inputs[i].checked = !inputs[i].checked;
      (inputs[i]._h.change || []).forEach(function (fn) { fn(); });
      return true;
    }
  }
  return false;
}
function __myChange(attrs, checked) {
  var target = __mkStub(attrs);
  target.checked = !!checked;
  target.tagName = "INPUT";
  target.parentNode = null;
  (__docHandlers.change || []).forEach(function (fn) { fn({ target: target }); });
}
function __myClick(attrs) {
  var target = __mkStub(attrs || {});
  target.tagName = "BUTTON";
  target.parentNode = null;
  (__docHandlers.click || []).forEach(function (fn) { fn({ target: target, preventDefault: function () {} }); });
}
function __myInput(id, value) {
  var target = __mkStub({});
  target.id = id;
  target.value = value;
  (__docHandlers.input || []).forEach(function (fn) { fn({ target: target }); });
}
"""


def inline_script(rel: str) -> str:
    path = ROOT / rel
    html = path.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    picked = [s for s in scripts if "(function ()" in s]
    if len(picked) != 1:
        raise SystemExit(f"{path}: 인라인 스크립트 1개를 찾을 수 없습니다 (발견 {len(picked)})")
    return (picked[0].replace("{{BASE}}", "").replace("{{ORIGIN}}", "https://example.com")
            .replace("{{BUILD_ID}}", "test"))


def shared_js() -> str:
    return (ROOT / "site" / "static" / "js" / "nexa-shared-data.js").read_text(encoding="utf-8")


def new_ctx(now_ms: int, storage: dict | None = None):
    import quickjs
    ctx = quickjs.Context()
    ctx.eval(PAGE_PRELUDE.replace("__FIXED_NOW_ARG__", str(now_ms)))
    if storage:
        for k, v in storage.items():
            ctx.eval("window.localStorage._d[%s] = %s;" % (json.dumps(k), json.dumps(v)))
    return ctx


def load_calendar(now_ms: int, storage: dict | None = None):
    ctx = new_ctx(now_ms, storage)
    ctx.eval(shared_js())
    ctx.eval(inline_script("site/extra/calendar/index.html"))
    return ctx


def load_feed(now_ms: int, storage: dict | None = None):
    ctx = new_ctx(now_ms, storage)
    ctx.eval(shared_js())
    ctx.eval((ROOT / "site" / "static" / "js" / "nexa-feed-data.js").read_text(encoding="utf-8"))
    ctx.eval(inline_script("site/extra/feed/index.html"))
    return ctx


def load_my(now_ms: int, storage: dict | None = None):
    ctx = new_ctx(now_ms, storage)
    ctx.eval(shared_js())
    ctx.eval(inline_script("site/extra/my/index.html"))
    return ctx


def txt(ctx, el_id: str) -> str:
    return str(ctx.eval("String((function(){var e=document.getElementById(%s); return e ? e.textContent : '';})())" % json.dumps(el_id)) or "")


def html_of(ctx, el_id: str) -> str:
    return str(ctx.eval("String((function(){var e=document.getElementById(%s); return e ? e.innerHTML : '';})())" % json.dumps(el_id)) or "")


def storage_get(ctx, key: str):
    return ctx.eval("window.localStorage.getItem(%s)" % json.dumps(key))


class Report:
    def __init__(self, title: str):
        self.title = title
        self.checks = 0
        self.problems: list[str] = []

    def ok(self, cond: bool, msg: str, detail: str = "") -> bool:
        self.checks += 1
        if not cond:
            line = msg + ((" — " + str(detail)) if detail else "")
            self.problems.append(line)
            print("FAIL " + line)
        else:
            print("PASS " + msg)
        return bool(cond)

    def finish(self) -> int:
        print("\n[034-E] %s — 검사 %d건 · 실패 %d건" % (self.title, self.checks, len(self.problems)))
        if self.problems:
            print("실패 목록:")
            for p in self.problems:
                print("  - " + p)
            return 1
        print("[034-E] 모두 통과")
        return 0
