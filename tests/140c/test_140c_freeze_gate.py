#!/usr/bin/env python3
"""140-C — 정적 v1 최종 Freeze `--strict` 실브라우저 게이트 (PR #254 140-B + PR #252 135-A 배너 JSON 결합).

대상 결합
- source `7fa6f398` + PR #254(`feat/140b-freeze-defects`, 140-B) + PR #252(`feat/135a-curation-and-banner-automation`)의
  `data/generated/home-alerts-banner.json` → 테스트 빌드 `dist/data/generated/home-alerts-banner.json` 실배선.

실행:
    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu \
      python3 tests/140c/test_140c_freeze_gate.py \
        --dist /workspace/work/140c-combined/dist \
        --shots /workspace/work/tft-140c-shots \
        --json /workspace/work/140c-data/gate-result.json --strict

    # 이 컨테이너에서는 Playwright Chromium 이 libnspr4 를 못 찾으므로 LD_LIBRARY_PATH 가 필요하다.
    # (GitHub Actions Ubuntu 러너에서는 불필요)

검증 항목 (`NEXA AI 작업 지시 보드 (140차)` §3 · 140-C)
1. PC CLS `< 0.1` & AA 대비 `>= 4.5:1` 자동 검증 (4뷰포트 360/390/768/1280px × 라이트/다크)
   - `/tft/@1280`·`/my/@1280` CLS `< 0.1`, `/lol/`·`/pokemon/`·`/codes/`·`/tft/@390`·`/my/@390` `< 0.1` 유지
   - 다크 활성 서브탭 · 라이트 `.tft-patch-badge` / `.dk-star` 대비 `>= 4.5:1` (핵심 14종 + 전체 텍스트 스캔)
   - 깨진 이미지 0건(공식 시너지 아이콘 21/21 포함) · 가로 스크롤 0건 · 콘솔/페이지 에러 0건
2. 실버·LoL 첫 화면 3초 컷 & 홈 알림 배너 E2E
   - `/silver-palace/` 360×800 · 390×844 임무 검색 입력창 `bottom <= viewportHeight`
   - `/lol/` 390 · 1280px 증강 3택 비교기 첫 화면(또는 최상단) 즉시 접근
   - `/ko/` 홈 `home-alerts-banner.json` 기반 배너 렌더 · 쿠폰 원클릭 복사 토스트(`aria-live="polite"`) ·
     닫기 상태 새로고침 유지 · JSON 없음/손상 시 조용히 숨김
3. 스크린샷 4장 (--shots 폴더)
   - tft-light-1280-freeze.png · silver-mobile-390-fold.png · lol-desktop-1280-fold.png · home-banner-1280.png

종료 코드: 0 = FAIL 없음 · 1 = FAIL(또는 --strict) · 2 = 검증 빌드 아님(140-B 미적용 / 배너 JSON 없음)
`--strict` 는 HOLD 없이 FAIL 만 판정한다(정적 v1 최종 Freeze 게이트).
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import threading
from collections import Counter
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

try:
    from playwright.sync_api import sync_playwright
except Exception as _e:  # noqa: BLE001
    sync_playwright = None  # type: ignore[assignment]
    _PW_IMPORT_ERROR = _e

ROOT = Path(__file__).resolve().parents[2]
VIEWPORTS = [("360", 360, 800), ("390", 390, 844), ("768", 768, 1024), ("1280", 1280, 800)]
VIEWPORTS2 = [("390", 390, 844), ("1280", 1280, 800)]
THEMES = ("light", "dark")
SWEEP_PAGES = ["/ko/", "/tft/", "/my/", "/lol/", "/pokemon/", "/codes/", "/silver-palace/"]
BANNER_PATH = "/data/generated/home-alerts-banner.json"
BANNER_LS_KEY = "nexa:home-banner-dismiss:v1"

PASSED = 0
FAILED = 0


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def check(name: str, cond: bool, detail: Any = "") -> bool:
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"PASS {name}" + (f" — {detail}" if detail != "" else ""))
        return True
    FAILED += 1
    print(f"FAIL {name} {detail}")
    return False


# ---------------------------------------------------------------- JS 측정식

CLS_INIT_JS = r"""
window.__nxcls = 0; window.__nxclsShifts = [];
try {
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) {
      if (e.hadRecentInput) continue;
      window.__nxcls += e.value;
      window.__nxclsShifts.push({v: +e.value.toFixed(4), t: Math.round(e.startTime),
        src: (e.sources || []).slice(0, 5).map((s) => ({
          tag: s.node ? s.node.tagName : '?',
          cls: s.node ? String(s.node.className || '').slice(0, 48) : '',
          y0: Math.round(s.previousRect.y), h0: Math.round(s.previousRect.height),
          y1: Math.round(s.currentRect.y), h1: Math.round(s.currentRect.height),
        }))});
    }
  }).observe({type: 'layout-shift', buffered: true});
} catch (e) {}
"""

CONTRAST_HELPERS = r"""
  const parse = (c) => { const m = String(c).match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return [p[0],p[1],p[2], p.length>3?p[3]:1]; };
  const blend = (fg, bg) => { const a = fg[3]; return [fg[0]*a+bg[0]*(1-a), fg[1]*a+bg[1]*(1-a), fg[2]*a+bg[2]*(1-a), 1]; };
  const lum = (c) => { const f=(v)=>{v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]); };
  const ratio = (a,b) => { const l1=lum(a), l2=lum(b); const hi=Math.max(l1,l2), lo=Math.min(l1,l2); return Math.round(((hi+0.05)/(lo+0.05))*100)/100; };
  const isDarkTheme = () => document.documentElement.getAttribute('data-theme') === 'dark';
  const bgOf = (el) => { const stack = []; let e = el; while (e) { const cs = getComputedStyle(e); const c = parse(cs.backgroundColor); if (c && c[3] > 0) stack.push(c); e = e.parentElement; } let base = isDarkTheme() ? [11,10,20,1] : [255,255,255,1]; for (let i=stack.length-1;i>=0;i--) base = blend(stack[i], base); return base; };
"""

CONTRAST_JS = " (sels) => {" + CONTRAST_HELPERS + r"""
  const out = {theme: document.documentElement.getAttribute('data-theme'), items:{}};
  for (const [k, sel] of Object.entries(sels)) {
    const el = document.querySelector(sel); if (!el) { out.items[k] = null; continue; }
    const cs = getComputedStyle(el); const fg = parse(cs.color); const bg = bgOf(el); const fgc = blend(fg, bg);
    out.items[k] = {contrast: ratio(fgc, bg), color: cs.color, bg: `rgb(${bg.slice(0,3).map(Math.round).join(',')})`, fs: cs.fontSize, fw: cs.fontWeight, text: (el.textContent || '').trim().slice(0, 24)};
  }
  return out;
}"""

# 133-C 핵심 14종 (TFT) — 140-B 토큰 분리 후 전부 4.5:1 이상이어야 한다.
CONTRAST_SELS = {
    "slim-h1": ".tft-slimhead h1 em",
    "slim-meta": ".tft-slim-meta",
    "patch-badge": ".tft-patch-badge",
    "patch-link": ".tft-patch-link",
    "dk-star": ".dk-star",
    "subtab-active": '.tft-subtabs button[aria-pressed="true"]',
    "subtab-inactive": '.tft-subtabs button[aria-pressed="false"]',
    "ctl-input": "#deck-q",
    "deck-name": "#deck-rows .deck .dk-name strong",
    "deck-rank": "#deck-rows .deck .dk-rank",
    "tier-badge": "#deck-rows .deck .tier",
    "stat-val": "#deck-rows .deck .dk-stat b",
    "stat-label": "#deck-rows .deck .dk-stat span",
    "syn-chip": "#deck-rows .deck .dk-syn i",
    "head-span": ".deck-head > span",
}

TEXT_SCAN_JS = "() => {" + CONTRAST_HELPERS + r"""
  const skipCls = /(nx-skip|nx-brand-sep|sr-only|visually-hidden|screen-reader)/;
  const out = [];
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('svg')) continue;
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) continue;
    if (el.closest('[hidden]')) continue;
    if (skipCls.test(String(el.className))) continue;
    if (cs.clip && cs.clip !== 'auto' && cs.position === 'absolute') continue;
    const txt = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join(' ').trim();
    if (!txt) continue;
    if (!/[0-9A-Za-z\uac00-\ud7a3\u4e00-\u9fff]/.test(txt)) continue;
    const fg = parse(cs.color); if (!fg) continue;
    const bg = bgOf(el); const fgc = blend(fg, bg);
    const fs = parseFloat(cs.fontSize); const fw = parseInt(cs.fontWeight, 10) || 400;
    const large = fs >= 24 || (fs >= 18.66 && fw >= 700);
    const need = large ? 3 : 4.5;
    const cr = ratio(fgc, bg);
    if (cr < need) out.push({tag: el.tagName, cls: String(el.className).slice(0, 60), txt: txt.slice(0, 28), cr, need,
      fg: cs.color, bg: `rgb(${bg.slice(0,3).map(Math.round).join(',')})`, fs, fw, ariaHidden: el.getAttribute('aria-hidden')});
  }
  const m = new Map();
  for (const o of out) { const k = [o.tag, o.cls, o.fg, o.bg, o.fs].join('|'); if (!m.has(k)) m.set(k, {...o, n: 0}); m.get(k).n++; }
  return {count: out.length, kinds: [...m.values()].sort((a, b) => b.n - a.n).slice(0, 20)};
}"""

FOLD_JS = r"""(sels) => {
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden' && !e.closest('[hidden]'); };
  const info = (sel) => {
    const e = document.querySelector(sel); if (!e) return null;
    const r = e.getBoundingClientRect(); const v = vis(e);
    return {top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), h: Math.round(r.height),
            visible: v, inFold: v && r.top >= 0 && r.bottom <= innerHeight, startsInFold: v && r.top >= 0 && r.top < innerHeight,
            text: (e.getAttribute('aria-label') || e.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40)};
  };
  const out = {vh: innerHeight, vw: innerWidth, sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth, items: {}};
  for (const s of sels) out.items[s] = info(s);
  return out;
}"""

VISIBLE_IMGS_JS = r"""() => {
  const vis = (i) => {
    if (!i.getClientRects || !i.getClientRects().length) return false;
    const r = i.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    const cs = getComputedStyle(i);
    return cs.display !== 'none' && cs.visibility !== 'hidden' && !i.closest('[hidden]');
  };
  const imgs = [...document.images].filter(vis);
  const pending = imgs.filter((i) => !i.complete);
  const broken = imgs.filter((i) => i.complete && i.naturalWidth === 0);
  return {
    total: document.images.length, visible: imgs.length, ok: imgs.length - pending.length - broken.length,
    pending: pending.length, broken: broken.length,
    brokenSrc: broken.slice(0, 8).map((i) => (i.currentSrc || i.src).slice(0, 90)),
    distinctSrc: new Set(imgs.map((i) => i.currentSrc || i.src)).size,
    autoFail: document.querySelectorAll('[data-nxs-auto-fail]').length,
    nxsFailed: document.querySelectorAll('img[data-nxs-failed="1"]').length,
    isBroken: document.querySelectorAll('.is-broken').length,
  };
}"""

SCROLL_SLOW_JS = r"""async (step) => {
  const s = step || 500;
  const H = document.documentElement.scrollHeight;
  for (let y = 0; y <= H; y += s) {
    window.scrollTo(0, y);
    await new Promise((r) => setTimeout(r, 180));
  }
  window.scrollTo(0, H);
  await new Promise((r) => setTimeout(r, 350));
  window.scrollTo(0, 0);
  await new Promise((r) => setTimeout(r, 150));
  return H;
}"""

TRAIT_ICONS_JS = r"""() => {
  const imgs = [...document.querySelectorAll('img')].filter((i) => (i.currentSrc || i.src).includes('/tft-trait/'));
  const map = {};
  for (const i of imgs) {
    const name = (i.currentSrc || i.src).split('/').pop();
    map[name] = !!(i.complete && i.naturalWidth > 0);
  }
  const names = Object.keys(map);
  return {nodes: imgs.length, distinct: names.length, ok: names.filter((n) => map[n]).length,
          bad: names.filter((n) => !map[n]), names: names.sort()};
}"""

LOL_FOLD_JS = r"""() => {
  const rect = (e) => { if (!e) return null; const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); const v = r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden' && !e.closest('[hidden]'); return {top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), w: Math.round(r.width), visible: v, startsInFold: v && r.top >= 0 && r.top < innerHeight}; };
  const cmp = document.querySelector('[data-component="LolAugmentCompare"]');
  const sub = document.querySelector('.nx099b-subtabs');
  const tab = document.getElementById('tab-mayhem');
  const btns = [...(cmp ? cmp.querySelectorAll('button') : [])].filter((b) => b.getBoundingClientRect().height > 0).slice(0, 6)
    .map((b) => ({t: b.textContent.trim().replace(/\s+/g, ' ').slice(0, 20), ...rect(b)}));
  const view = document.getElementById('view-mayhem');
  return {vh: innerHeight, vw: innerWidth, sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
    cmp: rect(cmp), sub: rect(sub), tabSelected: tab ? tab.getAttribute('aria-selected') : null,
    viewHidden: view ? !!view.hidden : null, buttons: btns,
    cmpDisplay: cmp ? getComputedStyle(cmp).display : null};
}"""

BANNER_DOM_JS = r"""() => {
  const strip = document.querySelector('.nx138-routine');
  const items = [...document.querySelectorAll('.nx140-banner')].map((b) => {
    const main = b.querySelector('.nx140-banner-main');
    const close = b.querySelector('.nx140-banner-close');
    const cr = close ? close.getBoundingClientRect() : null;
    const mr = main ? main.getBoundingClientRect() : null;
    return {
      text: b.textContent.replace(/\s+/g, ' ').trim(),
      component: b.getAttribute('data-component'),
      mainTag: main ? main.tagName : null,
      href: main ? main.getAttribute('href') : null,
      code: b.querySelector('code') ? b.querySelector('code').textContent : null,
      mainAria: main ? main.getAttribute('aria-label') : null,
      closeAria: close ? close.getAttribute('aria-label') : null,
      closeW: cr ? Math.round(cr.width) : null, closeH: cr ? Math.round(cr.height) : null,
      mainH: mr ? Math.round(mr.height) : null,
    };
  });
  const toast = document.querySelector('.nx138-toast');
  return {
    count: items.length, items,
    inStrip: !!(strip && strip.querySelector('.nx140-banner')),
    stripText: strip ? strip.textContent.replace(/\s+/g, ' ').trim().slice(0, 120) : null,
    toast: toast ? {text: toast.textContent, aria: toast.getAttribute('aria-live'), role: toast.getAttribute('role'),
      cls: toast.className, opacity: getComputedStyle(toast).opacity, display: getComputedStyle(toast).display} : null,
    sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
    ls: (() => { try { return window.localStorage.getItem('nexa:home-banner-dismiss:v1'); } catch (e) { return null; } })(),
  };
}"""


def attach_error_listeners(page):
    console_errors: list[str] = []
    page_errors: list[str] = []
    img_failed: list[str] = []
    img_resp: list[tuple[int, str]] = []
    page.on("console", lambda m, lst=console_errors: lst.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e, lst=page_errors: lst.append(str(e)))
    page.on("requestfailed", lambda r, lst=img_failed: lst.append(r.url) if r.resource_type == "image" else None)
    page.on("response", lambda r, lst=img_resp: lst.append((r.status, r.url)) if r.request.resource_type == "image" else None)
    return console_errors, page_errors, img_failed, img_resp


def wait_pending_imgs(page, max_s: int = 8) -> dict:
    st: dict[str, Any] = {}
    for _ in range(max_s):
        st = page.evaluate(VISIBLE_IMGS_JS)
        if st.get("pending", 0) == 0:
            break
        page.wait_for_timeout(1000)
    return st


# ---------------------------------------------------------------- G1. CLS

CLS_COMBOS: list[tuple[str, str, int, int, str]] = []
for _n, _w, _h in VIEWPORTS:
    for _t in THEMES:
        CLS_COMBOS.append(("/tft/", _n, _w, _h, _t))
for _n, _w, _h in VIEWPORTS:
    CLS_COMBOS.append(("/my/", _n, _w, _h, "light"))
for _p in ("/lol/", "/pokemon/", "/codes/"):
    for _n, _w, _h in VIEWPORTS2:
        CLS_COMBOS.append((_p, _n, _w, _h, "light"))


def audit_cls(browser, base: str, summary: dict[str, Any], trials: int, wait_ms: int) -> None:
    print("\n=== G1. CLS < 0.1 (PerformanceObserver layout-shift, hadRecentInput 제외) ===")
    out: dict[str, Any] = {}
    summary["cls"] = out
    for path, name, w, h, theme in CLS_COMBOS:
        vals: list[float] = []
        shifts: list[Any] = []
        themes_seen: list[Any] = []
        for _ in range(trials):
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            page.add_init_script(CLS_INIT_JS)
            if theme == "dark":
                # TFT 다크는 첫 페인트 전 저장 테마(nexa:tft:theme)로 켠다 — 클릭 입력(hadRecentInput) 간섭 없이 다크 사용자 콜드 로드와 동일
                page.add_init_script("try { localStorage.setItem('nexa:tft:theme', 'dark'); } catch (e) {}")
            page.goto(base + path, wait_until="load")
            page.wait_for_timeout(wait_ms)
            r = page.evaluate("() => ({cls: window.__nxcls, theme: document.documentElement.getAttribute('data-theme'), shifts: window.__nxclsShifts.slice(0, 6)})")
            vals.append(round(float(r["cls"]), 4))
            themes_seen.append(r.get("theme"))
            if r["shifts"]:
                shifts.append(r["shifts"][:3])
            ctx.close()
        mx = max(vals) if vals else 0.0
        out[f"{path}-{name}-{theme}"] = {"trials": vals, "max": mx, "shifts": shifts[:1], "themes": themes_seen}
        if theme == "dark":
            check(f"[CLS] {path} @{name} dark 테마 적용 = dark", all(t == "dark" for t in themes_seen), themes_seen)
        key3 = f"[CLS] {path} @{name} {theme} — trials {vals} · max {mx:.4f} · 기준 < 0.1"
        check(key3, mx < 0.1, {"shifts": shifts[:1]} if mx >= 0.1 else "")


# ---------------------------------------------------------------- G2. AA 대비

def audit_contrast(browser, base: str, summary: dict[str, Any]) -> None:
    print("\n=== G2. WCAG AA 대비 >= 4.5:1 (TFT 4뷰포트 × 라이트/다크) ===")
    out: dict[str, Any] = {}
    summary["contrast"] = out
    for theme in THEMES:
        for name, w, h in VIEWPORTS:
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            page.goto(base + "/tft/", wait_until="load")
            page.wait_for_timeout(500)
            if theme == "dark":
                page.click("#theme-btn")
                page.wait_for_timeout(250)
            actual = page.evaluate("() => document.documentElement.getAttribute('data-theme')")
            con = page.evaluate(CONTRAST_JS, CONTRAST_SELS)
            scan = page.evaluate(TEXT_SCAN_JS)
            items = con["items"]
            vals = {k: (v["contrast"] if v else None) for k, v in items.items()}
            bad = {k: v for k, v in vals.items() if v is None or v < 4.5}
            out[f"{theme}-{name}"] = {"theme": actual, "contrast": vals, "textScanCount": scan["count"],
                                      "textScanKinds": scan["kinds"][:6],
                                      "colors": {k: {"color": v["color"], "bg": v["bg"]} for k, v in items.items() if v}}
            check(f"[대비 {theme} {name}] 테마 상태 = {theme}", actual == theme, actual)
            check(f"[대비 {theme} {name}] 핵심 15종 AA >= 4.5:1 — 미달 {len(bad)}종 (최소 {min(v for v in vals.values() if v is not None):.2f})",
                  len(bad) == 0, bad)
            check(f"[대비 {theme} {name}] 전체 텍스트 스캔 4.5:1 미달 0건 (현재 {scan['count']}건)",
                  scan["count"] == 0, scan["kinds"][:4])
            if theme == "dark":
                a = items.get("subtab-active")
                check(f"[대비 dark {name}] 활성 서브탭 대비 >= 4.5:1 (실측 {a['contrast'] if a else None}:1 · {a['color'] if a else None} on {a['bg'] if a else None})",
                      bool(a) and a["contrast"] >= 4.5, a)
            else:
                pb = items.get("patch-badge")
                st = items.get("dk-star")
                check(f"[대비 light {name}] .tft-patch-badge 대비 >= 4.5:1 (실측 {pb['contrast'] if pb else None}:1)",
                      bool(pb) and pb["contrast"] >= 4.5, pb)
                check(f"[대비 light {name}] .dk-star 대비 >= 4.5:1 (실측 {st['contrast'] if st else None}:1)",
                      bool(st) and st["contrast"] >= 4.5, st)
            ctx.close()


# ---------------------------------------------------------------- G3. 페이지 전수 스윕

def audit_pages(browser, base: str, summary: dict[str, Any]) -> None:
    print("\n=== G3. 페이지 × 4뷰포트: 가로 스크롤 0 · 콘솔/페이지 에러 0 · 깨진 이미지 0 ===")
    out: dict[str, Any] = {}
    summary["sweep"] = out
    for name, w, h in VIEWPORTS:
        for path in SWEEP_PAGES:
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            console_errors, page_errors, img_failed, img_resp = attach_error_listeners(page)
            resp = page.goto(base + path, wait_until="load")
            page.wait_for_timeout(900)
            st = page.evaluate(VISIBLE_IMGS_JS)
            sw = page.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")
            non200 = [(s, u) for s, u in img_resp if s != 200]
            rec = {"status": resp.status if resp else None, "sw": sw, "imgs": st,
                   "consoleErrors": console_errors[:5], "pageErrors": page_errors[:5],
                   "imgFailed": img_failed[:5], "non200": non200[:5],
                   "statuses": dict(Counter(s for s, _ in img_resp))}
            out[f"{path}-{name}"] = rec
            tag = f"[스윕 {name}] {path}"
            check(f"{tag} 로드 200 · 가로 스크롤 0 ({sw[0]}/{sw[1]})",
                  (resp.status if resp else 0) == 200 and sw[0] <= sw[1], {"status": rec["status"], "sw": sw})
            check(f"{tag} console.error 0 · pageerror 0", len(console_errors) == 0 and len(page_errors) == 0,
                  {"console": console_errors[:3], "pageerror": page_errors[:3]})
            check(f"{tag} 깨진 이미지 0 (보임 {st['visible']} · ok {st['ok']} · pending {st['pending']} · broken {st['broken']}) · 실패 요청 0 · 비200 0",
                  st["broken"] == 0 and len(img_failed) == 0 and len(non200) == 0,
                  {"broken": st["brokenSrc"], "imgFailed": img_failed[:3], "non200": non200[:3]})
            if path == "/tft/":
                check(f"{tag} TFT 보이는 이미지 전부 로드 (pending {st['pending']} · ok {st['ok']}/{st['visible']})",
                      st["pending"] == 0 and st["ok"] == st["visible"], st)
            ctx.close()


def audit_deep_images(browser, base: str, summary: dict[str, Any]) -> None:
    print("\n=== G3-b. 지연 로딩 이미지 전수(LoL·실버 스크롤) + 공식 시너지 아이콘 21/21 ===")
    out: dict[str, Any] = {}
    summary["deepImages"] = out
    for name, w, h in VIEWPORTS2:
        for path in ("/lol/", "/silver-palace/"):
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            console_errors, page_errors, img_failed, img_resp = attach_error_listeners(page)
            page.goto(base + path, wait_until="load")
            page.wait_for_timeout(400)
            page.evaluate(SCROLL_SLOW_JS, 500)
            st = wait_pending_imgs(page, 8)
            non200 = [(s, u) for s, u in img_resp if s != 200]
            rec = {"visible": st["visible"], "ok": st["ok"], "pending": st["pending"], "broken": st["broken"],
                   "imgFailed": img_failed[:5], "non200": non200[:5], "consoleErrors": console_errors[:3],
                   "pageErrors": page_errors[:3]}
            out[f"{path}-{name}"] = rec
            check(f"[이미지 스크롤 {name}] {path} 깨진 이미지 0 (보임 {st['visible']} · ok {st['ok']} · pending {st['pending']} · broken {st['broken']}) · 실패 0 · 비200 0",
                  st["broken"] == 0 and len(img_failed) == 0 and len(non200) == 0, rec)
            check(f"[이미지 스크롤 {name}] {path} console.error 0 · pageerror 0",
                  len(console_errors) == 0 and len(page_errors) == 0,
                  {"console": console_errors[:3], "pageerror": page_errors[:3]})
            ctx.close()

    # TFT 공식 시너지 아이콘 21/21 (전 덱 확장 + 스크롤 후 lazy 로드 포함)
    html = (Path(summary["dist"]) / "tft" / "index.html").read_text(encoding="utf-8")
    expected = sorted(set(re.findall(r"tft-trait/[A-Za-z0-9_]+\.png", html)))
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    console_errors, page_errors, img_failed, img_resp = attach_error_listeners(page)
    page.goto(base + "/tft/", wait_until="load")
    page.wait_for_timeout(600)
    page.evaluate("() => { document.querySelectorAll('#deck-rows .dk-expand').forEach((b) => { if (b.getAttribute('aria-expanded') !== 'true') b.click(); }); }")
    page.wait_for_timeout(500)
    page.evaluate(SCROLL_SLOW_JS, 500)
    for _ in range(6):
        tr = page.evaluate(TRAIT_ICONS_JS)
        if tr["distinct"] >= len(expected) and tr["ok"] == tr["distinct"]:
            break
        page.wait_for_timeout(800)
    tr = page.evaluate(TRAIT_ICONS_JS)
    st = page.evaluate(VISIBLE_IMGS_JS)
    trait_resp = {u.split("/")[-1]: s for s, u in img_resp if "tft-trait" in u}
    non200_trait = {k: v for k, v in trait_resp.items() if v != 200}
    summary["tftTraitIcons"] = {"expected": len(expected), "distinct": tr["distinct"], "ok": tr["ok"],
                                "bad": tr["bad"], "nodes": tr["nodes"], "responses": len(trait_resp),
                                "non200": non200_trait, "htmlUrls": expected}
    check(f"[시너지 아이콘] 빌드 HTML 공식 시너지 아이콘 {len(expected)}종 = DOM {tr['distinct']}종 · 로드 {tr['ok']}/{tr['distinct']} (노드 {tr['nodes']}개)",
          len(expected) == 21 and tr["distinct"] == len(expected) and tr["ok"] == len(expected),
          {"bad": tr["bad"], "expected": len(expected), "distinct": tr["distinct"], "ok": tr["ok"], "nodes": tr["nodes"]})
    check(f"[시너지 아이콘] 공식 아이콘 HTTP 200 {len(trait_resp) - len(non200_trait)}/{len(trait_resp)} · 실패 요청 {len(img_failed)}",
          len(trait_resp) >= len(expected) and not non200_trait and len(img_failed) == 0, non200_trait)
    check(f"[시너지 아이콘] 전체 확장 후 깨진 이미지 0 · console/pageerror 0 (보임 {st['visible']} · broken {st['broken']})",
          st["broken"] == 0 and st["autoFail"] == 0 and st["nxsFailed"] == 0 and st["isBroken"] == 0
          and len(console_errors) == 0 and len(page_errors) == 0,
          {"broken": st["brokenSrc"], "autoFail": st["autoFail"], "console": console_errors[:3], "pageerror": page_errors[:3]})
    ctx.close()


# ---------------------------------------------------------------- G4. 실버 3초 컷

def audit_silver(browser, base: str, summary: dict[str, Any]) -> None:
    print("\n=== G4. 실버 팰리스 첫 화면 3초 컷 (360×800 · 390×844) ===")
    out: dict[str, Any] = {}
    summary["silver"] = out
    for name, w, h in [("360", 360, 800), ("390", 390, 844)]:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        console_errors, page_errors, img_failed, img_resp = attach_error_listeners(page)
        resp = page.goto(base + "/silver-palace/", wait_until="load")
        page.wait_for_timeout(600)
        n_input = page.locator("#search-input").count()
        fold = page.evaluate(FOLD_JS, ["#search-input", ".sp-mission-search", "main h1"])
        inp = fold["items"]["#search-input"]
        ms = fold["items"][".sp-mission-search"]
        rec: dict[str, Any] = {"status": resp.status if resp else None, "count": n_input, "input": inp,
                               "missionSearch": ms, "vh": fold["vh"], "sw": fold["sw"], "cw": fold["cw"]}
        check(f"[3초컷 실버 {name}] #search-input 단일({n_input}) · 보임 · bottom {inp['bottom'] if inp else None} <= vh {fold['vh']} (top {inp['top'] if inp else None})",
              (resp.status if resp else 0) == 200 and n_input == 1 and bool(inp and inp["visible"] and inp["top"] >= 0 and inp["bottom"] <= fold["vh"]),
              inp)
        check(f"[3초컷 실버 {name}] 임무 검색 블록 .sp-mission-search 첫 화면 노출 (top {ms['top'] if ms else None}–bottom {ms['bottom'] if ms else None} ≤ vh {fold['vh']})",
              bool(ms and ms["visible"] and ms["startsInFold"]), ms)
        # 검색 동작: 초성 'ㅅㄱㅅㅎ'
        try:
            page.fill("#search-input", "ㅅㄱㅅㅎ")
            page.wait_for_timeout(650)
            res = page.evaluate("""() => { const e = document.querySelector('#mission-list') || document.querySelector('.search-results'); const tab = document.querySelector('[data-tab="search"]'); return {exists: !!e, disp: e ? getComputedStyle(e).display : null, children: e ? e.children.length : 0, text: e ? e.textContent.trim().replace(/\\s+/g, ' ').slice(0, 70) : null, tabSelected: tab ? tab.getAttribute('aria-selected') : null, sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth}; }""")
        except Exception as e:  # noqa: BLE001
            res = {"error": str(e)}
        rec["search"] = res
        check(f"[3초컷 실버 {name}] 'ㅅㄱㅅㅎ' 입력 → 검색 탭 전환(aria-selected {res.get('tabSelected')}) · 결과 {res.get('children')}건",
              res.get("tabSelected") == "true" and res.get("children", 0) >= 1 and res.get("disp") != "none", res)
        check(f"[3초컷 실버 {name}] console.error 0 · pageerror 0 · 가로 스크롤 0 ({res.get('sw')}/{res.get('cw')})",
              len(console_errors) == 0 and len(page_errors) == 0 and res.get("sw", 1) <= res.get("cw", 0),
              {"console": console_errors[:3], "pageerror": page_errors[:3], "sw": res.get("sw"), "cw": res.get("cw")})
        out[name] = rec
        ctx.close()


# ---------------------------------------------------------------- G5. LoL 3초 컷

def audit_lol(browser, base: str, summary: dict[str, Any]) -> None:
    print("\n=== G5. LoL 첫 화면 3초 컷 — 증강 3택 비교기 (390×844 · 1280×800) ===")
    out: dict[str, Any] = {}
    summary["lol"] = out
    for name, w, h in [("390", 390, 844), ("1280", 1280, 800)]:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        console_errors, page_errors, img_failed, img_resp = attach_error_listeners(page)
        resp = page.goto(base + "/lol/", wait_until="load")
        page.wait_for_timeout(700)
        d = page.evaluate(LOL_FOLD_JS)
        cmp_, sub = d["cmp"], d["sub"]
        gap = (cmp_["top"] - sub["bottom"]) if (cmp_ and sub) else None
        in_fold_btn = [b for b in d["buttons"] if b["bottom"] <= d["vh"] and b["top"] >= 0 and b["visible"]]
        d["gapFromSubtabs"] = gap
        d["buttonsInFold"] = [b["t"] for b in in_fold_btn]
        d["consoleErrors"] = console_errors[:3]
        d["pageErrors"] = page_errors[:3]
        d["status"] = resp.status if resp else None
        out[name] = d
        check(f"[3초컷 LoL {name}] 기본 활성 탭 = 증바람 아수라장(aria-selected {d['tabSelected']}) · 뷰 숨김 {d['viewHidden']}",
              (resp.status if resp else 0) == 200 and d["tabSelected"] == "true" and d["viewHidden"] is False,
              {"tabSelected": d["tabSelected"], "viewHidden": d["viewHidden"]})
        check(f"[3초컷 LoL {name}] 증강 3택 비교기 첫 화면 노출 — top {cmp_['top'] if cmp_ else None} < vh {d['vh']} · 비교기 높이 {cmp_['h'] if cmp_ else None}px",
              bool(cmp_ and cmp_["visible"] and cmp_["startsInFold"]), cmp_)
        check(f"[3초컷 LoL {name}] 비교기 최상단 배치 — 서브탭 bottom {sub['bottom'] if sub else None} → 비교기 top {cmp_['top'] if cmp_ else None} (간격 {gap}px ≤ 40)",
              gap is not None and 0 <= gap <= 40, {"gap": gap})
        check(f"[3초컷 LoL {name}] 비교기 첫 조작 버튼 첫 화면 안 (in-fold: {d['buttonsInFold']})",
              len(in_fold_btn) >= 1, d["buttons"])
        check(f"[3초컷 LoL {name}] console.error 0 · pageerror 0 · 가로 스크롤 0 ({d['sw']}/{d['cw']})",
              len(console_errors) == 0 and len(page_errors) == 0 and d["sw"] <= d["cw"],
              {"console": console_errors[:3], "pageerror": page_errors[:3], "sw": d["sw"], "cw": d["cw"]})
        ctx.close()


# ---------------------------------------------------------------- G6. 홈 배너 E2E

def _banner_expected_text(b: dict[str, Any]) -> str:
    return str(b.get("title", ""))


def audit_home_banner(browser, base: str, summary: dict[str, Any], banner_json: dict[str, Any]) -> None:
    print("\n=== G6. 홈 알림 배너 E2E (135-A JSON 실배선) ===")
    out: dict[str, Any] = {}
    summary["banner"] = out
    banners = banner_json.get("banners") if isinstance(banner_json, dict) else None
    banners = banners if isinstance(banners, list) else []

    # 6.1 실제 135-A JSON 렌더 (1280 · 390)
    for name, w, h in [("1280", 1280, 800), ("390", 390, 844)]:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        console_errors, page_errors, _, _ = attach_error_listeners(page)
        banner_status: list[int] = []
        page.on("response", lambda r, lst=banner_status: lst.append(r.status) if r.url.endswith("home-alerts-banner.json") else None)
        resp = page.goto(base + "/ko/", wait_until="load")
        try:
            page.wait_for_selector(".nx140-banner", timeout=4000)
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(350)
        dom = page.evaluate(BANNER_DOM_JS)
        rec: dict[str, Any] = {"status": resp.status if resp else None, "bannerJsonStatus": banner_status,
                               "dom": dom, "consoleErrors": console_errors[:3], "pageErrors": page_errors[:3]}
        out[f"real-{name}"] = rec
        want = min(3, len(banners))
        check(f"[배너 {name}] /ko/ 로드 200 · banner JSON 200 응답 · 배너 {dom['count']}개 렌더 (기대 {want})",
              (resp.status if resp else 0) == 200 and banner_status == [200] and dom["count"] == want and want > 0,
              {"status": rec["status"], "json": banner_status, "count": dom["count"]})
        check(f"[배너 {name}] .nx138-routine 스트립 안에 HomeAlertBanner 렌더 · 가로 스크롤 0 ({dom['sw']}/{dom['cw']})",
              dom["inStrip"] and dom["sw"] <= dom["cw"] and all(i["component"] == "HomeAlertBanner" for i in dom["items"]),
              {"inStrip": dom["inStrip"], "sw": dom["sw"], "cw": dom["cw"]})
        item_ok = True
        item_detail = []
        for i, b in enumerate(banners[:want]):
            got = dom["items"][i] if i < len(dom["items"]) else None
            title = _banner_expected_text(b)
            dday = b.get("dday")
            need_dday = f"D-{dday}" if dday is not None and dday != "" else None
            ok = bool(got and title in got["text"] and (need_dday is None or need_dday in got["text"])
                      and (not b.get("href") or got["href"] == b.get("href"))
                      and got["closeAria"] and got["closeAria"].endswith("배너 닫기")
                      and (got["closeW"] or 0) >= 44 and (got["closeH"] or 0) >= 44)
            item_ok = item_ok and ok
            item_detail.append({"i": i, "id": b.get("id"), "ok": ok, "text": got["text"] if got else None,
                                "href": got["href"] if got else None, "dday": need_dday,
                                "close": [got["closeW"], got["closeH"]] if got else None})
        check(f"[배너 {name}] 상위 {want}개 제목·D-day·href 일치 · 닫기 버튼 44px+ (×{want})", item_ok, item_detail)
        check(f"[배너 {name}] console.error 0 · pageerror 0", len(console_errors) == 0 and len(page_errors) == 0,
              {"console": console_errors[:3], "pageerror": page_errors[:3]})
        ctx.close()

    # 6.2 실제 135-A JSON: 쿠폰 원클릭 복사 버튼(복사 → 토스트) 계약 검증
    coupon_cards = [b for b in banners[:3] if str(b.get("type", "")).startswith("coupon")]
    coupon_code_fields = [bool(b.get("code") or b.get("coupon") or b.get("coupon_code") or b.get("couponCode")) for b in coupon_cards]
    dom_real = out["real-1280"]["dom"]
    dom_code_buttons = [it["text"] for it in dom_real["items"] if it["mainTag"] == "BUTTON" and it["code"]]
    check("[배너 135-A 실데이터] 쿠폰 배너 카드에 code 계약 필드 존재 → 복사 버튼 렌더",
          bool(coupon_cards) and all(coupon_code_fields) and len(dom_code_buttons) >= 1,
          {"coupon_cards": [b.get("id") for b in coupon_cards], "json_code_fields": coupon_code_fields,
           "dom_copy_buttons": dom_code_buttons,
           "json_keys": sorted(coupon_cards[0].keys()) if coupon_cards else [],
           "rendered_main": [{"tag": it["mainTag"], "href": it["href"], "code": it["code"]} for it in dom_real["items"]]})
    out["real-contract"] = {"coupon_cards": [b.get("id") for b in coupon_cards], "json_code_fields": coupon_code_fields,
                            "dom_copy_buttons": dom_code_buttons,
                            "json_keys": sorted(coupon_cards[0].keys()) if coupon_cards else []}

    # 6.3 복사·토스트 기전 (code 필드가 있는 픽스처 JSON)
    fixture = {
        "schema_version": "1.0.0", "kind": "nexa-home-alerts-banner", "status": "fixture",
        "banners": [
            {"id": "fixture-coupon", "type": "coupon_expiring", "title": "원신 픽스처 쿠폰 만료 임박", "code": "PJ2KEBRAYSRM",
             "game": "원신", "dday": 3, "service_date": "2026-12-26", "href": "/codes/"},
            {"id": "fixture-patch", "type": "patch_upcoming", "title": "LoL 패치 예정", "game": "LoL", "dday": 12, "href": "/lol/"},
        ],
    }
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    try:
        ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    except Exception:  # noqa: BLE001
        pass
    page = ctx.new_page()
    console_errors, page_errors, _, _ = attach_error_listeners(page)
    page.route("**/data/generated/home-alerts-banner.json",
               lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(fixture, ensure_ascii=False)))
    page.goto(base + "/ko/", wait_until="load")
    try:
        page.wait_for_selector(".nx140-banner", timeout=4000)
    except Exception:  # noqa: BLE001
        pass
    page.wait_for_timeout(300)
    fx = page.evaluate(BANNER_DOM_JS)
    first = fx["items"][0] if fx["items"] else None
    check("[배너 픽스처] code 보유 쿠폰 배너 → BUTTON·<code>PJ2KEBRAYSRM</code>·aria-label '복사' 렌더 / code 없는 배너 → A href=/lol/",
          bool(first and first["mainTag"] == "BUTTON" and first["code"] == "PJ2KEBRAYSRM" and "복사" in (first["mainAria"] or "")
               and fx["items"][1]["mainTag"] == "A" and fx["items"][1]["href"] == "/lol/"),
          fx["items"])
    clicked = False
    if first and first["mainTag"] == "BUTTON":
        page.click(".nx140-banner .nx140-banner-main")
        page.wait_for_timeout(450)
        clicked = True
    fx2 = page.evaluate(BANNER_DOM_JS)
    toast = fx2["toast"]
    check("[배너 픽스처] 쿠폰 원클릭 클릭 → 토스트 aria-live=\"polite\" · role=status · '쿠폰 코드 복사됐어요' 노출",
          clicked and bool(toast) and toast["aria"] == "polite" and toast["role"] == "status"
          and "쿠폰 코드 복사됐어요" in (toast["text"] or "") and toast["opacity"] != "0" and toast["display"] != "none",
          toast)
    try:
        clip = page.evaluate("() => navigator.clipboard.readText()")
    except Exception as e:  # noqa: BLE001
        clip = f"ERR:{e}"
    check("[배너 픽스처] 클립보드에 쿠폰 코드 복사됨 (PJ2KEBRAYSRM)", clip == "PJ2KEBRAYSRM", clip)
    check("[배너 픽스처] console.error 0 · pageerror 0", len(console_errors) == 0 and len(page_errors) == 0,
          {"console": console_errors[:3], "pageerror": page_errors[:3]})
    out["fixture"] = {"dom": fx["items"], "toast": toast, "clipboard": clip}
    ctx.close()

    # 6.4 닫기 상태 새로고침 유지 · 24h 만료 복귀 (실제 JSON)
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    console_errors, page_errors, _, _ = attach_error_listeners(page)
    page.goto(base + "/ko/", wait_until="load")
    try:
        page.wait_for_selector(".nx140-banner", timeout=4000)
    except Exception:  # noqa: BLE001
        pass
    page.wait_for_timeout(300)
    before = page.evaluate(BANNER_DOM_JS)
    first_title = _banner_expected_text(banners[0]) if banners else ""
    dismissed_id = banners[0].get("id") if banners else None
    page.click(".nx140-banner .nx140-banner-close")
    page.wait_for_timeout(250)
    after = page.evaluate(BANNER_DOM_JS)
    ls_after = {}
    try:
        ls_after = json.loads(after["ls"] or "{}")
    except Exception:  # noqa: BLE001
        pass
    check(f"[배너 닫기] 첫 배너 닫기 → {before['count']}→{after['count']}개 · localStorage '{BANNER_LS_KEY}'에 {dismissed_id} 기록",
          after["count"] == before["count"] - 1 and dismissed_id in ls_after, {"ls": after["ls"], "count": after["count"]})
    page.reload(wait_until="load")
    try:
        page.wait_for_selector(".nx140-banner", timeout=4000)
    except Exception:  # noqa: BLE001
        pass
    page.wait_for_timeout(350)
    reloaded = page.evaluate(BANNER_DOM_JS)
    reloaded_titles = [it["text"] for it in reloaded["items"]]
    check(f"[배너 닫기] 새로고침 후에도 닫은 배너 '{first_title}' 미노출 · localStorage 유지 · 배너 {reloaded['count']}개",
          all(first_title not in t for t in reloaded_titles) and dismissed_id in (reloaded["ls"] or "") and reloaded["count"] == before["count"],
          {"texts": reloaded_titles, "ls": reloaded["ls"]})
    # 24h 경과 시 복귀
    page.evaluate("""(args) => { const d = JSON.parse(localStorage.getItem(args.k) || '{}'); if (d[args.id]) { d[args.id].t = Date.now() - 25 * 60 * 60 * 1000; d[args.id].serviceDate = ''; localStorage.setItem(args.k, JSON.stringify(d)); } }""",
                  {"k": BANNER_LS_KEY, "id": dismissed_id})
    page.reload(wait_until="load")
    try:
        page.wait_for_selector(".nx140-banner", timeout=4000)
    except Exception:  # noqa: BLE001
        pass
    page.wait_for_timeout(350)
    expired = page.evaluate(BANNER_DOM_JS)
    expired_titles = [it["text"] for it in expired["items"]]
    check(f"[배너 닫기] 24시간 경과 후 닫은 배너 재노출 ('{first_title}')",
          any(first_title in t for t in expired_titles), expired_titles)
    out["dismiss"] = {"before": before["count"], "after": after["count"], "reloaded": reloaded_titles,
                      "expiredTitles": expired_titles, "ls": reloaded["ls"],
                      "consoleErrors": console_errors[:3], "pageErrors": page_errors[:3]}
    ctx.close()

    # 6.5 JSON 없음(404) · 손상된 JSON → 조용히 숨김
    for mode in ("404", "badjson"):
        ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        console_errors, page_errors, _, _ = attach_error_listeners(page)
        if mode == "404":
            page.route("**/data/generated/home-alerts-banner.json", lambda route: route.fulfill(status=404, body="not found"))
        else:
            page.route("**/data/generated/home-alerts-banner.json", lambda route: route.fulfill(status=200, content_type="application/json", body="{bad json"))
        page.goto(base + "/ko/", wait_until="load")
        page.wait_for_timeout(800)
        dom = page.evaluate(BANNER_DOM_JS)
        js_console = [e for e in console_errors if "Failed to load resource" not in e]
        out[f"missing-{mode}"] = {"count": dom["count"], "sw": dom["sw"], "cw": dom["cw"],
                                  "consoleErrors": console_errors[:3], "pageErrors": page_errors[:3]}
        check(f"[배너 방어 {mode}] 배너 0개 · 가로 스크롤 0 · pageerror 0 · JS console.error 0",
              dom["count"] == 0 and dom["sw"] <= dom["cw"] and len(page_errors) == 0 and len(js_console) == 0,
              {"count": dom["count"], "pageerror": page_errors[:2], "console": console_errors[:2], "jsConsole": js_console[:2]})
        ctx.close()


# ---------------------------------------------------------------- G7. 스크린샷

def capture_screenshots(browser, base: str, shots: Path) -> list[dict[str, Any]]:
    print("\n=== G7. 스크린샷 4장 ===")
    shots.mkdir(parents=True, exist_ok=True)
    out: list[dict[str, Any]] = []

    def snap(name: str, path: str, w: int, h: int, wait_ms: int, wait_sel: str | None = None, dark: bool = False) -> None:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        page.goto(base + path, wait_until="load")
        if wait_sel:
            try:
                page.wait_for_selector(wait_sel, timeout=4000)
            except Exception:  # noqa: BLE001
                pass
        page.wait_for_timeout(wait_ms)
        if dark:
            try:
                page.click("#theme-btn")
                page.wait_for_timeout(250)
            except Exception:  # noqa: BLE001
                pass
        try:
            page.evaluate("async () => { await document.fonts.ready; }")
        except Exception:  # noqa: BLE001
            pass
        p = shots / name
        page.screenshot(path=str(p))
        out.append({"name": name, "path": str(p), "bytes": p.stat().st_size if p.exists() else 0,
                    "viewport": [w, h], "url": path})
        ctx.close()

    snap("tft-light-1280-freeze.png", "/tft/", 1280, 800, 900)
    snap("silver-mobile-390-fold.png", "/silver-palace/", 390, 844, 700)
    snap("lol-desktop-1280-fold.png", "/lol/", 1280, 800, 800)
    snap("home-banner-1280.png", "/ko/", 1280, 800, 400, wait_sel=".nx140-banner")

    for s in out:
        check(f"스크린샷 저장: {s['name']} ({s['bytes']} bytes · {s['viewport'][0]}×{s['viewport'][1]})",
              s["bytes"] > 5000, s["path"])
    return out


# ---------------------------------------------------------------- main

def setup_guard(dist: Path, banner_json_path: Path) -> tuple[bool, str, dict[str, Any] | None]:
    markers: dict[str, bool] = {}
    tft = dist / "tft" / "index.html"
    my = dist / "my" / "index.html"
    lol = dist / "lol" / "index.html"
    silver = dist / "silver-palace" / "index.html"
    ko = dist / "ko" / "index.html"
    js = dist / "assets" / "js" / "nexa-132b.js"
    css = dist / "assets" / "css" / "nexa-132b.css"
    if not (tft.exists() and my.exists() and lol.exists() and silver.exists() and ko.exists() and js.exists()):
        return False, "dist 산출물 부족 — `python3 scripts/build.py --clean` 먼저 실행", None
    tft_html = tft.read_text(encoding="utf-8")
    my_html = my.read_text(encoding="utf-8")
    lol_html = lol.read_text(encoding="utf-8")
    silver_html = silver.read_text(encoding="utf-8")
    js_txt = js.read_text(encoding="utf-8")
    css_txt = css.read_text(encoding="utf-8") if css.exists() else ""
    ko_html = ko.read_text(encoding="utf-8")
    markers["tft_140b_tokens"] = "--gold-badge-bg:#c8aa6e" in tft_html and "--subtab-active-bg:#5b2fc4" in tft_html
    markers["tft_140b_cls_reserve"] = "#deck-rows{min-height:560px}" in tft_html and ".tft-controlbar{min-height:110px}" in tft_html
    markers["my_140b_reserve"] = "#of-fav-row{min-height:52px}" in my_html and "#fav-grid{min-height:96px}" in my_html
    markers["silver_140b_top_search"] = 'data-component="MissionSearchTop"' in silver_html
    markers["lol_140b_compare_order"] = "#view-mayhem>.cmp-card{order:1}" in lol_html
    markers["home_banner_js"] = "home-alerts-banner.json" in js_txt and "HomeAlertBanner" in js_txt and "nexa:home-banner-dismiss:v1" in js_txt
    markers["home_banner_css"] = ".nx140-banner" in css_txt
    markers["ko_loads_132b"] = "nexa-132b.js" in ko_html
    if not all(markers.values()):
        return False, f"140-B(PR #254) 적용 빌드가 아닙니다: {markers}", markers
    if not banner_json_path.exists():
        return False, f"배너 JSON 없음: {banner_json_path} — PR #252 data/generated/home-alerts-banner.json 을 dist/data/generated/ 에 복사", markers
    try:
        data = json.loads(banner_json_path.read_text(encoding="utf-8"))
        assert isinstance(data.get("banners"), list) and len(data["banners"]) > 0
    except Exception as e:  # noqa: BLE001
        return False, f"배너 JSON 파싱 실패: {e}", markers
    return True, "", data


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--shots", default="/workspace/work/tft-140c-shots")
    ap.add_argument("--json", default="")
    ap.add_argument("--strict", action="store_true", help="정적 v1 최종 Freeze — FAIL 0 이 아니면 exit 1")
    ap.add_argument("--cls-trials", type=int, default=3, help="CLS 측정 반복 횟수(기본 3 · 최댓값으로 판정)")
    ap.add_argument("--cls-wait-ms", type=int, default=1400, help="load 후 CLS 관측 대기(ms)")
    args = ap.parse_args()
    dist = Path(args.dist)
    shots = Path(args.shots)
    if sync_playwright is None:
        print(f"[setup] playwright 없음: {_PW_IMPORT_ERROR}")
        return 2

    ok, why, banner_json = setup_guard(dist, dist / "data" / "generated" / "home-alerts-banner.json")
    if not ok:
        print(f"[setup] {why}")
        return 2

    summary: dict[str, Any] = {"dist": str(dist), "shots": str(shots), "clsTrials": args.cls_trials,
                               "clsWaitMs": args.cls_wait_ms, "bannerJson": str(dist / "data" / "generated" / "home-alerts-banner.json"),
                               "bannerSummary": {"banner_count": len(banner_json.get("banners", [])),
                                                 "as_of": banner_json.get("as_of"),
                                                 "ids": [b.get("id") for b in banner_json.get("banners", [])]}}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(dist)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()

            print("\n=== G0. 경로 · 배너 JSON ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            paths = {}
            for p in SWEEP_PAGES + [BANNER_PATH]:
                r = page.request.get(base + p, max_redirects=0)
                paths[p] = r.status
            ctx.close()
            summary["paths"] = paths
            for p in SWEEP_PAGES:
                check(f"G0. {p} 200", paths.get(p) == 200, paths.get(p))
            check(f"G0. {BANNER_PATH} 200 (135-A JSON 실배선)", paths.get(BANNER_PATH) == 200, paths.get(BANNER_PATH))

            audit_cls(browser, base, summary, args.cls_trials, args.cls_wait_ms)
            audit_contrast(browser, base, summary)
            audit_pages(browser, base, summary)
            audit_deep_images(browser, base, summary)
            audit_silver(browser, base, summary)
            audit_lol(browser, base, summary)
            audit_home_banner(browser, base, summary, banner_json)
            summary["shots"] = capture_screenshots(browser, base, shots)
            browser.close()
    finally:
        srv.shutdown()

    summary["passed"] = PASSED
    summary["failed"] = FAILED
    summary["verdict"] = "GO" if FAILED == 0 else "NO-GO"
    if args.json:
        jp = Path(args.json)
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n[json] {args.json}")

    print(f"\n{PASSED} passed, {FAILED} failed → 정적 v1 최종 판정: {summary['verdict']}")
    if FAILED:
        print("FAIL 항목은 위 로그의 `FAIL ` 줄을 참조.")
    return 1 if FAILED else 0


# ---------------------------------------------------------------- pytest 진입점
# 실브라우저 게이트는 Playwright + 결합 빌드 dist 가 필요하므로 위 스크립트로 실행한다.
# `pytest tests/140c/` 는 산출물(리포트)과 판정 기록의 존재만 가볍게 확인한다.
def test_140c_report_and_verdict_recorded():
    report = ROOT / "docs" / "140c-static-freeze-go-report.md"
    assert report.exists(), "docs/140c-static-freeze-go-report.md 없음"
    text = report.read_text(encoding="utf-8")
    assert "140-C" in text
    assert ("판정: GO" in text) or ("판정: NO-GO" in text)
    assert "tests/140c/test_140c_freeze_gate.py" in text


if __name__ == "__main__":
    raise SystemExit(main())
