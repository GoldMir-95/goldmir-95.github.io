#!/usr/bin/env python3
"""091-A GA4 호스트 가드·동의/거부·옵트아웃·모의 전송 검증 — quickjs(JS 런타임, 네트워크 0).

    python3 tests/091a/test_ga4_runtime_091a.py

검증 항목 (092-A 동의 우선 모델 반영)
1. ga4_loader_snippet(): 운영 호스트 + 명시적 동의(nexa:analytics:consent=granted)에서만 gtag.js 로더 1회 ·
   send_page_view:false · 자동 페이지뷰 0회. 동의 전·거부(denied)·철회(optout=1)·DNT·GPC·로컬에서는 0건
2. 로컬·미리보기·테스트(file:·127.0.0.1·localhost·[::1]·미리보기 도메인)에서는 스크립트·dataLayer·gtag 0건
3. chrome.js + 로더(모의 dataLayer): page_view 문서당 1회(이중 초기화 포함), 쿼리·해시·검색 원문·
   이메일·전화번호·전체 URL·referrer 원문 미전송, page_location 은 쿼리·해시 없는 주소
4. 리로드(저장소 유지)·동의(grant)/거부(deny)·철회·DNT/GPC 동작 — 동의 전 페이지에서 허용 클릭 시 page_view 1회 보정
5. 호스트 게이트: 로컬 호스트에서 gtag 이벤트 함수가 있어도 전달 0건
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

CHROME = (ROOT / "site/static/js/chrome.js").read_text(encoding="utf-8")
# 211-A: 운영 호스트 하드코딩 폐기 — config.json site_origin 호스트에서 파생.
_CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ORIGIN = str(_CONFIG.get("site_origin") or "https://goldmir-95.github.io").rstrip("/")
HOST = builder.origin_hostname(ORIGIN)
GA4_ID = "G-TEST091A"
SNIPPET_HTML = builder.ga4_loader_snippet(GA4_ID, HOST)
SNIPPET_JS = re.search(r"<script>(.*?)</script>", SNIPPET_HTML, re.S).group(1)

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


def prod_loc(pathname: str = "/ko/pokemon/") -> dict:
    return {
        "protocol": "https:",
        "hostname": HOST,
        "host": HOST,
        "origin": "https://" + HOST,
        "pathname": pathname,
        "search": "?q=secretquery&email=user@example.com",
        "hash": "#tab-type",
    }


def loc_with(hostname: str, protocol: str = "https:", host: str | None = None, pathname: str = "/ko/") -> dict:
    host = hostname if host is None else host
    origin = "null" if protocol == "file:" else f"{protocol}//{host}"
    return {"protocol": protocol, "hostname": hostname, "host": host, "origin": origin,
            "pathname": pathname, "search": "?q=secretquery", "hash": "#tab-type"}


# ------------------------------------------------------------------ 로더 단독 컨텍스트
LOADER_PRELUDE = """
var __store = {};
var window = globalThis;
window.localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; },
  setItem: function (k, v) { __store[k] = String(v); },
  removeItem: function (k) { delete __store[k]; }
};
var navigator = {doNotTrack: null, globalPrivacyControl: false};
window.navigator = navigator;
var __scripts = [];
var document = {
  title: "NEXA 테스트",
  head: { appendChild: function (s) { __scripts.push(s); } },
  createElement: function (tag) { return {tagName: String(tag).toUpperCase(), async: false, src: ""}; },
  body: { hasAttribute: function () { return false; }, getAttribute: function () { return null; } },
  documentElement: { getAttribute: function () { return "ko"; } },
  referrer: "",
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; },
  addEventListener: function () {}
};
window.document = document;
"""


def run_loader(location: dict, storage: dict | None = None, nav: dict | None = None) -> dict:
    ctx = quickjs.Context()
    ctx.eval(LOADER_PRELUDE)
    ctx.eval("var location = " + json.dumps(location) + "; window.location = location;")
    if storage:
        ctx.eval("__store = " + json.dumps(storage) + ";")
    if nav is not None:
        ctx.eval("navigator = " + json.dumps(nav) + "; window.navigator = navigator;")
    ctx.eval(SNIPPET_JS)
    return json.loads(ctx.eval("""JSON.stringify({
      scripts: __scripts.map(function (s) { return s.src || ""; }),
      dataLayer: (window.dataLayer || []).length,
      commands: (window.dataLayer || []).map(function(x) { return x[0]; }),
      defaults: window.dataLayer && window.dataLayer[0] && window.dataLayer[0][1],
      gtag: typeof window.gtag,
      host: window.__NEXA_ANALYTICS_HOST__ || "",
      configured: window.__NEXA_ANALYTICS_CONFIGURED__ === true,
      consent: window.__NEXA_ANALYTICS_CONSENT__ ? window.__NEXA_ANALYTICS_CONSENT__.state() : "",
      events: Array.prototype.map.call(window.dataLayer || [], function (x) {
        var a = Array.prototype.slice.call(x);
        if (a[0] === "config") return a[2] && a[2].send_page_view;
        return null;
      }).filter(function (x) { return x !== null; })
    })"""))


# 1. 운영 호스트 — 동의 전에는 0건, 동의(granted)일 때만 gtag.js 1회, config 1회(send_page_view:false)
prod = run_loader(prod_loc())
check("운영 호스트·동의 전: gtag.js 0 · dataLayer 0 · gtag 없음 · configured=true · state=undecided",
      prod["scripts"] == [] and prod["dataLayer"] == 0 and prod["gtag"] == "undefined"
      and prod["configured"] is True and prod["consent"] == "undecided", str(prod))
prod_ok = run_loader(prod_loc(), storage={"nexa:analytics:consent": "granted"})
check("운영 호스트·동의 후: gtag.js 로더 1회 · id=G-TEST091A",
      prod_ok["scripts"] == [f"https://www.googletagmanager.com/gtag/js?id={GA4_ID}"], str(prod_ok["scripts"]))
check("운영 호스트·동의 후: gtag 함수 정의 + dataLayer 에 set·js·config 3건(send_page_view:false)",
      prod_ok["gtag"] == "function" and prod_ok["dataLayer"] == 3
      and prod_ok["commands"] == ["set", "js", "config"]
      and prod_ok["defaults"]["send_page_view"] is False
      and prod_ok["defaults"]["page_location"] == prod_loc()["origin"] + prod_loc()["pathname"]
      and prod_ok["defaults"]["page_referrer"] == "" and prod_ok["events"] == [False]
      and prod_ok["consent"] == "granted", str(prod_ok))
check("운영 호스트: window.__NEXA_ANALYTICS_HOST__ = 운영 호스트", prod_ok["host"] == HOST)

# 로컬·미리보기·테스트·file: → 0건
non_prod = [
    ("localhost", loc_with("localhost", "http:")),
    ("127.0.0.1", loc_with("127.0.0.1", "http:")),
    ("[::1]", loc_with("::1", "http:", "[::1]")),
    ("0.0.0.0", loc_with("0.0.0.0", "http:")),
    ("192.168.0.10", loc_with("192.168.0.10", "http:")),
    ("file:", loc_with("", "file:", "", "/ko/index.html")),
    ("preview.pages.dev", loc_with("abc123.gmeta.pages.dev", "https:", "abc123.gmeta.pages.dev")),
    ("example.test", loc_with("example.test", "http:")),
]
for label, loc in non_prod:
    out = run_loader(loc)
    check(f"비운영 주소 {label}: 로더 스크립트 0 · dataLayer 0 · gtag 없음",
          out["scripts"] == [] and out["dataLayer"] == 0 and out["gtag"] == "undefined"
          and out["host"] == HOST, str(out))

# 2. 동의 전·거부·철회·DNT·GPC
optout = run_loader(prod_loc(), storage={"nexa:analytics:optout": "1"})
check("운영 호스트 + 철회(nexa:analytics:optout=1): gtag.js 0건 · dataLayer 0",
      optout["scripts"] == [] and optout["dataLayer"] == 0 and optout["gtag"] == "undefined"
      and optout["consent"] == "denied", str(optout))
denied = run_loader(prod_loc(), storage={"nexa:analytics:consent": "denied"})
check("운영 호스트 + 거부(nexa:analytics:consent=denied): gtag.js 0건 · dataLayer 0",
      denied["scripts"] == [] and denied["dataLayer"] == 0 and denied["gtag"] == "undefined"
      and denied["consent"] == "denied", str(denied))
dnt = run_loader(prod_loc(), storage={"nexa:analytics:consent": "granted"}, nav={"doNotTrack": "1", "globalPrivacyControl": False})
check("운영 호스트 + 동의여도 DNT=1: gtag.js 0건", dnt["scripts"] == [] and dnt["dataLayer"] == 0, str(dnt))
gpc = run_loader(prod_loc(), storage={"nexa:analytics:consent": "granted"}, nav={"doNotTrack": None, "globalPrivacyControl": True})
check("운영 호스트 + 동의여도 GPC: gtag.js 0건", gpc["scripts"] == [] and gpc["dataLayer"] == 0, str(gpc))

# ------------------------------------------------------------------ chrome.js + 로더 컨텍스트
CHROME_PRELUDE = """
var __store = {STORAGE};
var window = globalThis;
window.localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; },
  setItem: function (k, v) { __store[k] = String(v); },
  removeItem: function (k) { delete __store[k]; }
};
var navigator = {NAV};
window.navigator = navigator;
var __scripts = [];
var __timers = [];
var setTimeout = function (fn) { __timers.push(fn); return __timers.length; };
var clearTimeout = function () {};
var __flush = function () { var list = __timers; __timers = []; list.forEach(function (f) { f(); }); };
var __handlers = {};
var document = {
  title: "NEXA 테스트",
  referrer: "https://ref.example/result?token=abc123secret&email=user9@example.com",
  head: { appendChild: function (s) { __scripts.push(s); } },
  createElement: function (tag) { return {tagName: String(tag).toUpperCase(), async: false, src: ""}; },
  body: {
    hasAttribute: function (n) { return n === "data-page"; },
    getAttribute: function (n) {
      if (n === "data-page") return "hub";
      if (n === "data-game") return "pokemon";
      if (n === "data-lang") return "ko";
      return null;
    }
  },
  documentElement: { getAttribute: function (n) { return n === "lang" ? "ko" : null; } },
  querySelector: function (sel) {
    if (sel === "[data-search-results]") return {children: {length: 2}};
    if (sel === "[data-search-empty]") return {hidden: true};
    if (sel === "[data-search-input]") return {value: ""};
    if (sel === 'link[rel="canonical"]') return {getAttribute: function () { return CANONICAL_URL; }};
    return null;
  },
  querySelectorAll: function () { return []; },
  addEventListener: function (type, fn) { __handlers[type] = fn; }
};
window.document = document;
var location = LOCATION;
window.location = location;
"""


def run_page(location: dict, storage: dict | None = None, nav: dict | None = None,
             with_loader: bool = True, eval_chrome: bool = True,
             manual_gtag: bool = False, eval_chrome_twice: bool = False) -> tuple[quickjs.Context, dict]:
    ctx = quickjs.Context()
    prelude = (CHROME_PRELUDE
               .replace("{STORAGE}", json.dumps(storage or {}))
               .replace("{NAV}", json.dumps(nav if nav is not None else {"doNotTrack": None, "globalPrivacyControl": False}))
               .replace("CANONICAL_URL", json.dumps(f"https://{HOST}/ko/"))
               .replace("LOCATION", json.dumps(location)))
    ctx.eval(prelude)
    if with_loader:
        ctx.eval(SNIPPET_JS)
    if manual_gtag:
        ctx.eval("window.gtag = function () { window.dataLayer = window.dataLayer || []; "
                 "window.dataLayer.push(Array.prototype.slice.call(arguments)); };")
    if eval_chrome:
        ctx.eval(CHROME)
        if eval_chrome_twice:
            ctx.eval(CHROME)
    return ctx, read_state(ctx)


STATE_JS = """JSON.stringify({
  scripts: __scripts.map(function (s) { return s.src || ""; }),
  gtag: typeof window.gtag,
  host: window.__NEXA_ANALYTICS_HOST__ || "",
  dataLayer: Array.prototype.map.call(window.dataLayer || [], function (x) {
    var a = Array.prototype.slice.call(x);
    if (a[0] === "js") return ["js"];
    if (a[0] === "set") return ["set", a[1]];
    if (a[0] === "config") return ["config", a[1], {send_page_view: !!(a[2] && a[2].send_page_view)}];
    return ["event", a[1], a[2] || {}];
  }),
  store: __store,
  analytics: window.NEXA_ANALYTICS ? window.NEXA_ANALYTICS.summary() : null,
  enabled: window.NEXA_ANALYTICS ? window.NEXA_ANALYTICS.enabled() : null
})"""


def read_state(ctx: quickjs.Context) -> dict:
    return json.loads(ctx.eval(STATE_JS))


def events_of(state: dict, name: str | None = None) -> list:
    out = [e for e in state["dataLayer"] if e[0] == "event"]
    if name is not None:
        out = [e for e in out if e[1] == name]
    return out


# 3. 운영 호스트 + 로더 + chrome.js (명시적 동의 후) — page_view 1회, 안전한 payload
GRANTED = {"nexa:analytics:consent": "granted"}
ctx, st = run_page(prod_loc(), storage=GRANTED)
check("운영 호스트: 로더 1회 + gtag 함수 + config 1회",
      st["scripts"] == [f"https://www.googletagmanager.com/gtag/js?id={GA4_ID}"]
      and st["gtag"] == "function" and [e for e in st["dataLayer"] if e[0] == "config"]
      and [e for e in st["dataLayer"] if e[0] == "config"][0][2]["send_page_view"] is False, str(st["dataLayer"][:4]))
pv = events_of(st, "page_view")
check("page_view 문서당 정확히 1회 전송", len(pv) == 1, str(len(pv)))
payload = pv[0][2] if pv else {}
check("page_view: path 는 쿼리·해시 없는 경로(/ko/pokemon/)", payload.get("path") == "/ko/pokemon/", str(payload))
check("page_view: page_location 은 쿼리·해시를 뺀 운영 주소",
      payload.get("page_location") == f"https://{HOST}/ko/pokemon/", str(payload.get("page_location")))
check("page_view: page_referrer 는 빈 값(자동 referrer 원문 덮어쓰기)", payload.get("page_referrer") == "")
check("page_view: lang·page·game 안전 필드 유지",
      payload.get("lang") == "ko" and payload.get("page") == "hub" and payload.get("game") == "pokemon")
raw_dl = json.dumps(st["dataLayer"], ensure_ascii=False)
leaks = [w for w in ("secretquery", "user@example.com", "#tab-type", "token=abc123secret",
                     "ref.example", "user9@example.com", "?q=") if w in raw_dl]
check("모의 전송(dataLayer)에 쿼리·해시·이메일·referrer 원문·전체 URL 유출 0", not leaks, str(leaks))
check("로컬 통계(nexa:analytics:v1)에도 pageviews 1건(브라우저 로컬만)",
      st["analytics"] and st["analytics"]["pageviews"]["total"] == 1)

# 검색 이벤트 — 검색 원문·이메일 미전송
ctx.eval("window.NEXA_TRACK('search', {q: '비밀검색어 user@example.com', results: 2, lang: 'ko'});")
ctx.eval("window.NEXA_TRACK('search_no_result', {q: '010-1234-5678 비밀', results: 0, lang: 'ko'});")
ctx.eval("window.NEXA_TRACK('select_item', {item: '제목 user2@example.com', label: '라벨', href: '/ko/x/?token=abc123secret#frag', lang: 'ko'});")
ctx.eval("window.NEXA_TRACK('favorite_toggle', {slug: 'pokemon', on: true, email: 'user4@example.com', memo: '비밀메모'});")
ctx.eval("window.NEXA_ANALYTICS.trackComplete('coupon-copy', 'copy');")
st = read_state(ctx)
raw_dl = json.dumps(st["dataLayer"], ensure_ascii=False)
for label, secret in (("검색어 원문", "비밀검색어"), ("이메일", "user@example.com"), ("이메일2", "user2@example.com"),
                      ("이메일4", "user4@example.com"), ("전화번호", "010-1234-5678"),
                      ("쿼리 토큰", "abc123secret"), ("referrer", "ref.example"), ("메모", "비밀메모"),
                      ("해시", "frag")):
    check(f"모의 전송에 {label} 유출 없음", secret not in raw_dl)
search_ev = events_of(st, "search")
check("search 이벤트: results 유지 + q 원문 대신 has_q/q_len 버킷",
      len(search_ev) == 1 and search_ev[0][2].get("results") == 2
      and "q" not in search_ev[0][2] and search_ev[0][2].get("has_q") is True
      and "q_len" in search_ev[0][2], str(search_ev[:1]))
item_ev = events_of(st, "select_item")
check("select_item: href 는 경로만(쿼리·해시 제거)", item_ev and item_ev[0][2].get("path") == "/ko/x/", str(item_ev[:1]))
comp_ev = events_of(st, "tool_complete")
check("tool_complete: tool·action·game·lang + 안전 page_location",
      len(comp_ev) == 1 and comp_ev[0][2].get("tool") == "coupon-copy"
      and comp_ev[0][2].get("action") == "copy" and comp_ev[0][2].get("page_location") == f"https://{HOST}/ko/pokemon/",
      str(comp_ev[:1]))

# 이중 초기화 — chrome.js 를 한 번 더 실행해도 page_view 1회
ctx2, st2 = run_page(prod_loc(), storage=GRANTED, eval_chrome_twice=True)
check("chrome.js 이중 초기화: page_view 는 여전히 1회(중복 0)", len(events_of(st2, "page_view")) == 1)
check("이중 초기화: 로컬 통계 pageviews 도 1건", st2["analytics"]["pageviews"]["total"] == 1)

# 4. 리로드 (저장소 유지) — 새 문서마다 1회, 로컬 누적은 2
ctx3, st3 = run_page(prod_loc("/ko/"), storage=st["store"])
check("리로드(같은 저장소): 새 문서에서 page_view 1회 전송", len(events_of(st3, "page_view")) == 1)
check("리로드: 로컬 통계 pageviews 누적 2", st3["analytics"]["pageviews"]["total"] == 2)

# 옵트아웃 후 리로드 → 수집·전송 0
ctx.eval("window.NEXA_ANALYTICS.setEnabled(false);")
st_off = read_state(ctx)
check("setEnabled(false): 옵트아웃 키 저장 + 로컬 통계 삭제",
      st_off["store"].get("nexa:analytics:optout") == "1" and "nexa:analytics:v1" not in st_off["store"]
      and st_off["enabled"] is False, str(st_off["store"].keys()))
ctx4, st4 = run_page(prod_loc(), storage=st_off["store"])
check("옵트아웃 상태 리로드: gtag.js 로더 0 · dataLayer 0 · page_view 0",
      st4["scripts"] == [] and st4["dataLayer"] == [] and not events_of(st4, "page_view"), str(st4["scripts"]))
check("옵트아웃 상태 리로드: 로컬 통계 재생성 안 함",
      "nexa:analytics:v1" not in st4["store"] and st4["enabled"] is False)

# 동의(재활성화) 후 리로드 → 다시 수집
ctx4.eval("window.NEXA_ANALYTICS.setEnabled(true);")
st_on_state = read_state(ctx4)
check("setEnabled(true): 옵트아웃 키 제거", "nexa:analytics:optout" not in st_on_state["store"])
ctx5, st5 = run_page(prod_loc(), storage=st_on_state["store"])
check("재동의 후 리로드: gtag.js 1회 · page_view 1회 · 로컬 pageviews 1",
      st5["scripts"] == [f"https://www.googletagmanager.com/gtag/js?id={GA4_ID}"]
      and len(events_of(st5, "page_view")) == 1 and st5["analytics"]["pageviews"]["total"] == 1)

# DNT / GPC → 수집·전송 0 (chrome.js 와 로더 모두)
for label, nav in (("DNT", {"doNotTrack": "1", "globalPrivacyControl": False}),
                   ("GPC", {"doNotTrack": None, "globalPrivacyControl": True})):
    ctxd, std = run_page(prod_loc(), storage=GRANTED, nav=nav)
    check(f"{label}: 로더 0 · dataLayer 0 · 로컬 통계 pageviews 0",
          std["scripts"] == [] and std["dataLayer"] == []
          and (std["analytics"] is None or std["analytics"]["pageviews"]["total"] == 0), str(std["scripts"]))

# 3-b. 092-A 동의 흐름 — 동의 전 0건, 허용 클릭 후 page_view 1회, 거부/철회 후 0건
ctx0, st0 = run_page(prod_loc())
check("동의 전 운영 페이지: gtag 0 · 외부 page_view 0 · 로컬 통계만 1건",
      st0["gtag"] == "undefined" and st0["dataLayer"] == []
      and st0["analytics"] and st0["analytics"]["pageviews"]["total"] == 1, str(st0["dataLayer"][:2]))
ctx0.eval("window.__NEXA_ANALYTICS_CONSENT__.grant();")
st_g = read_state(ctx0)
pv_g = events_of(st_g, "page_view")
check("동의 직후 grant(): gtag.js 1회 로드 + page_view 1회 보정 전송",
      st_g["scripts"] == [f"https://www.googletagmanager.com/gtag/js?id={GA4_ID}"] and len(pv_g) == 1,
      f"scripts={st_g['scripts']} pv={len(pv_g)}")
check("grant() 보정 page_view: 쿼리·해시·referrer 원문 없음 · 로컬 통계 중복 증가 0",
      pv_g and pv_g[0][2].get("page_location") == f"https://{HOST}/ko/pokemon/"
      and pv_g[0][2].get("page_referrer") == ""
      and "secretquery" not in json.dumps(st_g["dataLayer"])
      and "/ko/pokemon/" in json.dumps(st_g["dataLayer"])
      and st_g["store"].get("nexa:analytics:consent") == "granted", str(pv_g[:1]))
ctx0.eval("window.__NEXA_ANALYTICS_CONSENT__.grant();")
check("grant() 다시 호출해도 gtag.js·page_view 중복 0",
      len(events_of(read_state(ctx0), "page_view")) == 1 and len(json.loads(ctx0.eval("JSON.stringify(__scripts)"))) == 1)
ctx0.eval("window.NEXA_TRACK('search', {q: '비밀검색어', results: 1, lang: 'ko'});")
check("동의 후 이벤트는 정상 전송(검색어 원문 제외)",
      len(events_of(read_state(ctx0), "search")) == 1 and "비밀검색어" not in json.dumps(read_state(ctx0)["dataLayer"], ensure_ascii=False))
ctx0.eval("window.__NEXA_ANALYTICS_CONSENT__.deny();")
st_d = read_state(ctx0)
check("배너 거부/철회 deny(): consent=denied·optout=1·로컬 통계 삭제",
      st_d["store"].get("nexa:analytics:consent") == "denied" and st_d["store"].get("nexa:analytics:optout") == "1"
      and "nexa:analytics:v1" not in st_d["store"], str(st_d["store"].keys()))
before = len(st_d["dataLayer"])
ctx0.eval("window.NEXA_TRACK('search', {q: '철회후', results: 1, lang: 'ko'});")
st_after = read_state(ctx0)
check("철회 후 이벤트 전송 0건", len(st_after["dataLayer"]) == before, str(len(st_after["dataLayer"]) - before))
ctx_d, st_dr = run_page(prod_loc(), storage=st_d["store"])
check("거부/철회 상태 리로드: gtag.js 0 · dataLayer 0 · page_view 0",
      st_dr["scripts"] == [] and st_dr["dataLayer"] == [] and not events_of(st_dr, "page_view"), str(st_dr["scripts"]))

# 5. 호스트 게이트 — 로컬 호스트인데 gtag 이벤트 함수가 있어도 전달 0
# (마커가 없으면 기존 테스트 호환으로 동작하므로, 운영 호스트 마커를 넣고 실행해 게이트를 확인한다)
ctx6 = quickjs.Context()
ctx6.eval(CHROME_PRELUDE.replace("{STORAGE}", "{}")
          .replace("{NAV}", json.dumps({"doNotTrack": None, "globalPrivacyControl": False}))
          .replace("LOCATION", json.dumps(loc_with("localhost", "http:"))))
ctx6.eval(f"window.__NEXA_ANALYTICS_HOST__ = '{HOST}';")
ctx6.eval("window.gtag = function () { window.dataLayer = window.dataLayer || []; "
          "window.dataLayer.push(Array.prototype.slice.call(arguments)); };")
ctx6.eval(CHROME)
st6 = read_state(ctx6)
check("로컬 호스트 + 운영 호스트 마커 + gtag 함수 존재: chrome.js 전달 0건(호스트 게이트)",
      events_of(st6) == [] and st6["dataLayer"] == [], str(st6["dataLayer"][:2]))
check("호스트 게이트 상황에서도 로컬 통계(pageviews)는 기록(브라우저 로컬만)",
      st6["analytics"] and st6["analytics"]["pageviews"]["total"] == 1)
check("화면에 보이는 URL·해시는 여전히 정상 기록되지 않음 — 로컬 통계 paths 는 경로만",
      list(st6["analytics"]["pageviews"]["paths"].keys()) == ["/ko/"])

# sink 훅은 호스트와 무관하게 sanitize 된 값만 받는다
ctx6.eval("var __sink=[]; window.NEXA_ANALYTICS.sink = function(n, p){ __sink.push([n, p]); }; "
          "window.NEXA_TRACK('search', {q: 'user@example.com 비밀검색', results: 1, lang: 'ko'});")
sink_raw = ctx6.eval("JSON.stringify(__sink)")
check("sink 훅: sanitize 된 payload 만 전달(원문 검색어·이메일 없음)",
      "비밀검색" not in sink_raw and "user@example.com" not in sink_raw and "has_q" in sink_raw, sink_raw)

print(f"\n[091-A runtime] {passed} passed · {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
