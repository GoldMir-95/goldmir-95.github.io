#!/usr/bin/env python3
"""092-A 개인정보 보호 — GA4 기본 OFF · 명시적 동의/거부/철회 경로 quickjs 검증 (네트워크 0).

    python3 tests/092a/test_privacy_consent_092a.py

검증 항목
1. 기본 설정(analytics.enabled=false·ga4_id="")이면 로더·배너·gtag 문자열이 산출물에 0건.
2. 운영 모의 호스트 + 테스트 ID(G-TEST092A):
   · 동의 전 → 로더 0 · gtag/dataLayer 없음 · 하단 선택 배너(#nx-consent)에 허용/거부 버튼
   · 거부 클릭 → consent=denied·optout=1 · gtag.js 0건 · 배너 닫힘(설정 버튼만)
   · 철회(허용 후 설정 → 거부) → 이후 이벤트 전송 0 · 로컬 통계 삭제 · 리로드 0건
   · DNT/GPC → 로더 0 · 배너도 0건 (명시 동의가 저장돼 있어도 0건)
   · 동의 후 → gtag.js 1회 · 문서당 page_view 정확히 1회(이중 초기화·동의 직후 보정 포함)
   · 검색어·쿼리·해시·referrer·이메일·메모 등 사용자 입력 유출 0
3. 로컬·미리보기·file: 주소 → 로더 0 · 배너 0.
4. 광고 설정(adsense)은 이 작업에서 바뀌지 않음(기본 dist 광고 로더는 운영 호스트 전용 그대로).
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
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
HOST = "goldmir-95.github.io"
GA4_ID = "G-TEST092A"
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
        "protocol": "https:", "hostname": HOST, "host": HOST, "origin": "https://" + HOST,
        "pathname": pathname, "search": "?q=secretquery&email=user@example.com", "hash": "#tab-type",
    }


def loc_with(hostname: str, protocol: str = "https:", host: str | None = None, pathname: str = "/ko/") -> dict:
    host = hostname if host is None else host
    return {"protocol": protocol, "hostname": hostname, "host": host,
            "origin": "null" if protocol == "file:" else f"{protocol}//{host}",
            "pathname": pathname, "search": "?q=secretquery", "hash": "#tab-type"}


# 작은 DOM 모의 — 배너 요소 생성·클릭·제거를 기록합니다.
MINI_DOM = r"""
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
function __mk(tag) {
  return {
    tagName: String(tag).toUpperCase(), children: [], attrs: {}, textContent: "", parentNode: null,
    _handlers: {},
    setAttribute: function (k, v) { this.attrs[k] = String(v); },
    getAttribute: function (k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    addEventListener: function (type, fn) { this._handlers[type] = fn; },
    click: function () { if (this._handlers.click) this._handlers.click(); },
    appendChild: function (c) { this.children.push(c); c.parentNode = this; return c; },
    removeChild: function (c) { this.children = this.children.filter(function (x) { return x !== c; }); c.parentNode = null; return c; }
  };
}
function __find(root, id) {
  if (!root) return null;
  if (root.attrs && root.attrs.id === id) return root;
  var kids = root.children || [];
  for (var i = 0; i < kids.length; i += 1) { var f = __find(kids[i], id); if (f) return f; }
  return null;
}
var document = {
  title: "NEXA 테스트", referrer: "https://ref.example/result?token=abc123secret&email=user9@example.com",
  head: { appendChild: function (s) { __scripts.push(s); } },
  createElement: function (tag) { return __mk(tag); },
  body: { children: [], attrs: {"data-page": "hub", "data-game": "pokemon", "data-lang": "ko"},
    hasAttribute: function (n) { return Object.prototype.hasOwnProperty.call(this.attrs, n); },
    getAttribute: function (n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) ? this.attrs[n] : null; },
    appendChild: function (c) { this.children.push(c); c.parentNode = this; return c; },
    removeChild: function (c) { this.children = this.children.filter(function (x) { return x !== c; }); c.parentNode = null; return c; } },
  documentElement: { attrs: {"lang": "ko"}, getAttribute: function (n) { return this.attrs[n] || null; } },
  querySelector: function (sel) {
    if (sel === "[data-search-results]") return { children: { length: 2 } };
    if (sel === "[data-search-empty]") return { hidden: true };
    if (sel === "[data-search-input]") return { value: "" };
    if (sel === 'link[rel="canonical"]') return { getAttribute: function () { return "https://goldmir-95.github.io/ko/"; } };
    return null;
  },
  querySelectorAll: function () { return []; },
  addEventListener: function () {}
};
window.document = document;
var location = LOCATION;
window.location = location;
var __timers = [];
var setTimeout = function (fn) { __timers.push(fn); return __timers.length; };
var clearTimeout = function () {};
"""

STATE_JS = r"""JSON.stringify({
  scripts: __scripts.map(function (s) { return s.src || ""; }),
  gtag: typeof window.gtag,
  dataLayerType: typeof window.dataLayer,
  host: window.__NEXA_ANALYTICS_HOST__ || "",
  configured: window.__NEXA_ANALYTICS_CONFIGURED__ === true,
  consentState: window.__NEXA_ANALYTICS_CONSENT__ ? window.__NEXA_ANALYTICS_CONSENT__.state() : "",
  banner: !!__find(document.body, "nx-consent"),
  allowBtn: !!__find(document.body, "nx-consent-allow"),
  denyBtn: !!__find(document.body, "nx-consent-deny"),
  closeBtn: !!__find(document.body, "nx-consent-close"),
  launcher: !!__find(document.body, "nx-consent-open"),
  store: __store,
  dataLayer: Array.prototype.map.call(window.dataLayer || [], function (x) {
    var a = Array.prototype.slice.call(x);
    if (a[0] === "js") return ["js"];
    if (a[0] === "set") return ["set", a[1]];
    if (a[0] === "config") return ["config", a[1], {send_page_view: !!(a[2] && a[2].send_page_view)}];
    if (a[0] === "consent") return ["consent", a[1], a[2] || {}];
    return ["event", a[1], a[2] || {}];
  }),
  stats: window.NEXA_ANALYTICS ? window.NEXA_ANALYTICS.summary() : null
})"""


def run_page(location: dict, storage: dict | None = None, nav: dict | None = None,
             with_loader: bool = True, eval_chrome: bool = True, eval_chrome_twice: bool = False) -> tuple[quickjs.Context, dict]:
    ctx = quickjs.Context()
    pre = (MINI_DOM
           .replace("{STORAGE}", json.dumps(storage or {}))
           .replace("{NAV}", json.dumps(nav if nav is not None else {"doNotTrack": None, "globalPrivacyControl": False}))
           .replace("LOCATION", json.dumps(location)))
    ctx.eval(pre)
    if with_loader:
        ctx.eval(SNIPPET_JS)
    if eval_chrome:
        ctx.eval(CHROME)
        if eval_chrome_twice:
            ctx.eval(CHROME)
    return ctx, state(ctx)


def state(ctx: quickjs.Context) -> dict:
    return json.loads(ctx.eval(STATE_JS))


def click(ctx: quickjs.Context, el_id: str) -> None:
    ctx.eval(f"__find(document.body, {json.dumps(el_id)}).click();")


def events(st: dict, name: str | None = None) -> list:
    out = [e for e in st["dataLayer"] if e[0] == "event"]
    if name is not None:
        out = [e for e in out if e[1] == name]
    return out


# ================================================================= 1. 기본 OFF
ana = CONFIG.get("analytics") or {}
check("기본 config: analytics.enabled=false · ga4_id 빈 값",
      ana.get("enabled") is False and str(ana.get("ga4_id") or "") == "", str(ana))
site = builder.Site("https://" + HOST)
check("빌더: enabled=false/ga4_id 빈 값/잘못된 ID → GA4 스니펫 0",
      "googletagmanager" not in site.analytics_snippet())
orig_ana = site.config.get("analytics")
try:
    site.config["analytics"] = {"enabled": True, "ga4_id": "", "cloudflare_token": ""}
    a1 = site.analytics_snippet()
    site.config["analytics"] = {"enabled": True, "ga4_id": "not-an-id", "cloudflare_token": ""}
    a2 = site.analytics_snippet()
    site.config["analytics"] = {"enabled": True, "ga4_id": GA4_ID, "cloudflare_token": ""}
    a3 = site.analytics_snippet()
finally:
    site.config["analytics"] = orig_ana
check("빌더: enabled=true+ga4_id 빈 값 → 스니펫 0", "googletagmanager" not in a1)
check("빌더: 잘못된 ga4_id → 스니펫 0", "googletagmanager" not in a2)
check("빌더: enabled=true+유효 ID → 동의 우선 로더 1개(동의 키·배너 ID·send_page_view:false 포함)",
      a3.count("googletagmanager.com/gtag/js?id=" + GA4_ID) == 1
      and "nexa:analytics:consent" in a3 and "nexa:analytics:optout" in a3
      and "nx-consent-allow" in a3 and "nx-consent-deny" in a3 and "send_page_view:false" in a3
      and a3.count("__NEXA_ANALYTICS_HOST__") == 1)
dist = ROOT / "dist"
if dist.exists():
    html_files = list(dist.rglob("*.html"))
    leaks = [p.relative_to(dist).as_posix() for p in html_files
             if any(w in p.read_text(encoding="utf-8") for w in ("googletagmanager", "nx-consent", "__NEXA_ANALYTICS_CONFIGURED__"))]
    check("기본 dist: 로더·동의 배너·동의 키 0건 (HTML 전체)", not leaks, str(leaks[:3]))
    # 255-A: 무광고 클린 모드 — 광고 설정은 보류(비활성·client 없음), dist 에 애드센스 0건
    ads = CONFIG.get("adsense") or {}
    ads_txt = (dist / "ads.txt").read_text(encoding="utf-8") if (dist / "ads.txt").exists() else ""
    check("광고 설정 보류(255-A 무광고 클린 모드): adsense.enabled=false·client 빈값·ads.txt 보류 주석만·로더 0",
          ads.get("enabled") is False and str(ads.get("client") or "") == ""
          and bool(ads_txt) and "보류" in ads_txt and "google.com," not in ads_txt and "ca-pub-" not in ads_txt
          and "adsbygoogle" not in CHROME
          and "adsbygoogle" not in (dist / "ko/index.html").read_text(encoding="utf-8"))
else:
    check("dist 존재(먼저 build.py 실행)", False)

# ================================================================= 2. 운영 모의 흐름
ctx, st = run_page(prod_loc())
check("운영·동의 전: 로더 0 · gtag/dataLayer 없음 · configured=true · state=undecided",
      st["scripts"] == [] and st["gtag"] == "undefined" and st["dataLayerType"] == "undefined"
      and st["configured"] is True and st["consentState"] == "undecided", str(st)[:220])
check("운영·동의 전: 하단 선택 배너(#nx-consent) + 허용/거부 버튼, 설정 버튼은 없음",
      st["banner"] is True and st["allowBtn"] is True and st["denyBtn"] is True and st["launcher"] is False)

# 동의 전에는 트리거된 이벤트도 외부 전송 0
ctx.eval("window.NEXA_TRACK('search', {q: '비밀검색어 user@example.com', results: 2, lang: 'ko'});")
st_pre = state(ctx)
check("동의 전: 페이지 이벤트·검색 이벤트 모두 외부 전송 0(dataLayer 없음)",
      st_pre["dataLayer"] == [] and st_pre["gtag"] == "undefined")
check("동의 전: 로컬 통계(pageviews 1)만 브라우저에 기록", st_pre["stats"] and st_pre["stats"]["pageviews"]["total"] == 1)

# 허용 클릭 → 그 자리에서 gtag.js 1회 로드 + 문서당 page_view 1회
click(ctx, "nx-consent-allow")
st_g = state(ctx)
pv = events(st_g, "page_view")
check("허용 클릭: consent=granted · optout 없음 · gtag.js 정확히 1회",
      st_g["store"].get("nexa:analytics:consent") == "granted" and "nexa:analytics:optout" not in st_g["store"]
      and st_g["scripts"] == [f"https://www.googletagmanager.com/gtag/js?id={GA4_ID}"], str(st_g["scripts"]))
check("허용 클릭: config(send_page_view:false) 1회 + page_view 정확히 1회",
      len([e for e in st_g["dataLayer"] if e[0] == "config"]) == 1 and len(pv) == 1, str(st_g["dataLayer"][:4]))
check("허용 클릭: 배너 닫힘 + 설정 버튼(#nx-consent-open) 표시",
      st_g["banner"] is False and st_g["launcher"] is True)

# 유출 점검 — 동의 후 이벤트들
ctx.eval("window.NEXA_TRACK('search', {q: '비밀검색어 user@example.com', results: 2, lang: 'ko'});")
ctx.eval("window.NEXA_TRACK('search_no_result', {q: '010-1234-5678 비밀', results: 0, lang: 'ko'});")
ctx.eval("window.NEXA_TRACK('select_item', {item: '제목 user2@example.com', label: '라벨', href: '/ko/x/?token=abc123secret#frag', lang: 'ko'});")
ctx.eval("window.NEXA_TRACK('favorite_toggle', {slug: 'pokemon', on: true, email: 'user4@example.com', memo: '비밀메모'});")
ctx.eval("window.NEXA_ANALYTICS.trackComplete('coupon-copy', 'copy');")
st_e = state(ctx)
raw = json.dumps(st_e["dataLayer"], ensure_ascii=False)
leaks_found = [w for w in ("secretquery", "user@example.com", "user2@example.com", "user4@example.com",
                           "user9@example.com", "token=abc123secret", "ref.example", "비밀검색어",
                           "비밀메모", "010-1234-5678", "#frag", "#tab-type", "?q=") if w in raw]
check("유출 점검: 검색어·쿼리·해시·referrer·이메일·전화·메모 원문 0 (dataLayer 전체)", not leaks_found, str(leaks_found))
pv_all = events(st_e, "page_view")
check("page_view 는 문서당 여전히 1회(동의 후 다른 이벤트가 와도 추가 page_view 0)", len(pv_all) == 1, str(len(pv_all)))
payload = pv_all[0][2] if pv_all else {}
check("page_view: page_location=http origin+pathname(쿼리·해시 0) · page_referrer 빈 값",
      payload.get("page_location") == "https://" + HOST + "/ko/pokemon/" and payload.get("page_referrer") == "",
      str(payload))
check("search 이벤트: q 원문 없이 has_q/q_len 버킷만",
      all("q" not in e[2] and "has_q" in e[2] and "q_len" in e[2] for e in events(st_e) if e[1].startswith("search")))

# 이중 초기화·리로드
ctx2, st2 = run_page(prod_loc(), storage={"nexa:analytics:consent": "granted"}, eval_chrome_twice=True)
check("동의 저장 상태: 새 문서에서 gtag.js 1회 · page_view 1회(이중 초기화에도 1회) · 배너 자동 표시 0",
      st2["scripts"] == [f"https://www.googletagmanager.com/gtag/js?id={GA4_ID}"] and len(events(st2, "page_view")) == 1
      and st2["banner"] is False and st2["launcher"] is True, str(len(events(st2, "page_view"))))

# 철회: 설정 열기 → 거부 클릭
click(ctx, "nx-consent-open")
st_open = state(ctx)
check("설정 버튼 클릭: 동의 패널 다시 열림(허용·거부·닫기)",
      st_open["banner"] is True and st_open["allowBtn"] and st_open["denyBtn"] and st_open["closeBtn"])
click(ctx, "nx-consent-deny")
st_w = state(ctx)
check("철회 클릭: consent=denied · optout=1 · 로컬 통계 삭제 · 배너 닫힘+설정 버튼",
      st_w["store"].get("nexa:analytics:consent") == "denied" and st_w["store"].get("nexa:analytics:optout") == "1"
      and "nexa:analytics:v1" not in st_w["store"] and st_w["banner"] is False and st_w["launcher"] is True)
before = len(st_w["dataLayer"])
ctx.eval("window.NEXA_TRACK('search', {q: '철회후', results: 1, lang: 'ko'});")
st_w2 = state(ctx)
check("철회 후: 추가 이벤트 전송 0", len(st_w2["dataLayer"]) == before, str(len(st_w2["dataLayer"]) - before))
ctx_w, st_wr = run_page(prod_loc(), storage=st_w["store"])
check("철회 상태 리로드: gtag.js 0 · dataLayer 없음 · 배너 자동 표시 0 · 설정 버튼 유지",
      st_wr["scripts"] == [] and st_wr["dataLayer"] == [] and st_wr["banner"] is False and st_wr["launcher"] is True,
      str(st_wr["scripts"]))

# 거부: 첫 방문에서 바로 거부
ctxd0, st_d0 = run_page(prod_loc())
click(ctxd0, "nx-consent-deny")
st_d1 = state(ctxd0)
check("첫 방문 거부 클릭: gtag.js 0 · gtag 없음 · consent=denied · optout=1",
      st_d1["scripts"] == [] and st_d1["gtag"] == "undefined" and st_d1["store"].get("nexa:analytics:consent") == "denied"
      and st_d1["store"].get("nexa:analytics:optout") == "1" and st_d1["banner"] is False)
ctx_d2, st_d2 = run_page(prod_loc(), storage={"nexa:analytics:consent": "denied"})
check("거부(consent=denied) 상태 리로드: gtag.js 0 · dataLayer 없음 · 배너 자동 표시 0",
      st_d2["scripts"] == [] and st_d2["dataLayer"] == [] and st_d2["banner"] is False and st_d2["launcher"] is True)

# DNT / GPC — 동의가 저장돼 있어도 0건 · 배너 0건
for label, nav in (("DNT", {"doNotTrack": "1", "globalPrivacyControl": False}),
                   ("GPC", {"doNotTrack": None, "globalPrivacyControl": True})):
    ctxn, stn = run_page(prod_loc(), storage={"nexa:analytics:consent": "granted"}, nav=nav)
    check(f"{label}(동의 저장 상태여도): gtag.js 0 · dataLayer 없음 · 배너/버튼 0",
          stn["scripts"] == [] and stn["dataLayer"] == [] and stn["banner"] is False and stn["launcher"] is False
          and (stn["stats"] is None or stn["stats"]["pageviews"]["total"] == 0), str(stn)[:180])

# ================================================================= 3. 로컬·미리보기·file:
for label, loc in (("localhost", loc_with("localhost", "http:")),
                   ("127.0.0.1", loc_with("127.0.0.1", "http:")),
                   ("file:", loc_with("", "file:", "", "/ko/index.html")),
                   ("preview.pages.dev", loc_with("abc123.gmeta.pages.dev", "https:"))):
    ctxl, stl = run_page(loc, storage={"nexa:analytics:consent": "granted"})
    check(f"{label}(동의 저장 상태여도): 로더 0 · dataLayer 없음 · 배너 0",
          stl["scripts"] == [] and stl["dataLayer"] == [] and stl["banner"] is False and stl["launcher"] is False,
          str(stl)[:180])

print(f"\n[092-A consent] {passed} passed · {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
