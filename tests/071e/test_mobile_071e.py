#!/usr/bin/env python3
"""071-E 홈·calendar·feed·MY 모바일 한 손 조작 대개선 — Playwright Chromium 회귀 테스트.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/071e/test_mobile_071e.py

dist/ 를 로컬 HTTP 서버로 열어 4개 화면(홈 ko/en/zh-hant · calendar · feed · MY)을 검증합니다.
  1) 390×844 · 1280×800 × 라이트/다크 × 즐겨찾기 있음/없음: 콘솔 오류 0 · 가로 넘침 0 ·
     카드 순서(내 게임 바 → 오늘 핵심) · 하단 이동 바(390 표시/1280 숨김 · 현재 탭 · 44~54px) ·
     대비 4.5:1 이상 · 글자 11.5px 이상 · 터치 44px 이상
  2) 첫 화면(390×844) 핵심 노출: #of-top 이 하단 바 위에 들어오고,
     홈은 검색 · 내 게임 바 · 오늘 핵심 · 빠른 이동 타일/칩이 고정 하단 바(#of-dock)에 가리지 않으며,
     calendar/feed/MY 는 본문 첫 카드가 첫 화면에 들어옵니다.
  3) 4화면 순서·간격 일관성(390): 헤더/히어로 → #of-top 8px, 내 게임 → 오늘 핵심 8px,
     오늘 핵심 → 본문 8px, 카드 패딩·제목 크기·하단 바 높이·본문 하단 여백 동일, 탭바 48px 이하.
  4) 홈 1280×800: 빠른 이동(.hf-quick) 하단이 화면 하단(800px) 이내 · 랭킹과 2열(랭킹 왼쪽).
  5) PR #117 리뷰(PRR_kwDOWTwN6s8AAAABf8-ulA) 기준: 라이트/다크 × 즐겨찾기 유무 4조합에서
     스크롤 없이 빠른 이동 타일을 실제 클릭해 이동합니다(스크롤 이동 없음 · 하단 바에 안 가림).
  6) PR #118 리뷰(PRR_kwDOWTwN6s8AAAABf9sxXQ) 기준: KST 2026-12-21 20:40(실버 쿠폰 1 + 패치 2건)에
     즐겨찾기 6·7·12개 × 라이트/다크 390×844 한국어 홈에서 내 게임 바 칩 전부가 44px 이상,
     한 줄을 넘어도 .hf-quick 하단이 #of-dock 상단을 넘지 않고, 마지막 칩까지 스크롤 없이
     실제 클릭해 이동합니다.
"""
from __future__ import annotations

import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading
from datetime import datetime, timedelta, timezone

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"

FAVS = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"},
])
# PR #118 리뷰: 기존 6개에 tft 를 더한 7개, 최대 12개(MAX_FAVS) 상태.
FAVS_SEVEN = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"}, {"slug": "tft"},
])
FAVS_TWELVE = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"}, {"slug": "tft"},
    {"slug": "palworld-mobile"}, {"slug": "gta-6"}, {"slug": "arc-raiders"},
    {"slug": "dednet"}, {"slug": "maplestory"},
])
KST = timezone(timedelta(hours=9))
RECENT = json.dumps(["명조 4.0", "원신"])
TOOL_THEME_KEY = {"calendar": "nexa:cal:theme", "feed": "nexa:feed:theme", "my": "nexa:my:theme"}

# (경로, 이름, 홈 여부, 우선 탭 href)
SCREENS = [
    ("ko/", "ko", True, "/ko/"),
    ("en/", "en", True, "/en/"),
    ("zh-hant/", "zh", True, "/zh-hant/"),
    ("calendar/", "calendar", False, "/calendar/"),
    ("feed/", "feed", False, "/feed/"),
    ("my/", "my", False, "/my/"),
]

CONTRAST_JS = r"""() => {
  function parseRGB(s){ let m=s.match(/rgba?\(([^)]+)\)/); if(m){ const p=m[1].split(',').map(x=>parseFloat(x)); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; } m=s.match(/color\(srgb\s+([^)]+)\)/); if(m){ const p=m[1].split(/[\s\/]+/).map(x=>parseFloat(x)); return {r:p[0]*255,g:p[1]*255,b:p[2]*255,a:p.length>3?p[3]:1}; } return null; }
  function lum(c){ const f=(v)=>{v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); }
  function bgOf(el){ let e=el; while(e){ const c=parseRGB(getComputedStyle(e).backgroundColor); if(c && c.a>0.95) return c; e=e.parentElement; } return {r:255,g:255,b:255,a:1}; }
  const roots=[document.querySelector('#of-top'), document.querySelector('#of-dock'), document.querySelector('.hero--hub'), document.querySelector('#home-flow')].filter(Boolean);
  const out=[];
  for (const root of roots) {
    if (getComputedStyle(root).display === 'none') continue;
    for (const el of root.querySelectorAll('*')) {
      const hasText = Array.from(el.childNodes).some(n=>n.nodeType===3 && n.textContent.trim());
      if (!hasText) continue;
      const r=el.getBoundingClientRect(); if(!r.width||!r.height) continue;
      const cs=getComputedStyle(el); if (cs.display==='none'||cs.visibility==='hidden') continue;
      if (el.closest('[hidden]')) continue;
      if (el.closest('.cover-fallback')) continue;
      const fg=parseRGB(cs.color), bg=bgOf(el); if(!fg||!bg) continue;
      const l1=lum(fg), l2=lum(bg); const ratio=(Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);
      const fs=parseFloat(cs.fontSize);
      if (ratio < 4.5 || fs < 11.5) out.push({t:(el.textContent||'').trim().slice(0,26), cls:String(el.className).slice(0,34), fs, ratio:+ratio.toFixed(2)});
    }
  }
  return out.slice(0, 12);
}"""

TOUCH_JS = r"""() => {
  const roots=[document.querySelector('#of-top'), document.querySelector('#of-dock'), document.querySelector('.hero--hub'), document.querySelector('#home-flow')].filter(Boolean);
  const bad=[];
  for (const root of roots) {
    if (getComputedStyle(root).display === 'none') continue;
    for (const n of root.querySelectorAll('a, button')) {
      const r=n.getBoundingClientRect(); if (!r.width || !r.height) continue;
      const cs=getComputedStyle(n); if (cs.visibility==='hidden'||cs.display==='none') continue;
      if (n.closest('[hidden]') || n.closest('.cover-fallback')) continue;
      if (n.disabled) continue;
      if (r.height < 44) bad.push({t:(n.innerText||'').trim().slice(0,22), h:Math.round(r.height)});
    }
  }
  return bad.slice(0, 12);
}"""

INFO_JS = r"""(page) => {
  const q = (s) => document.querySelector(s);
  const qa = (s) => Array.from(document.querySelectorAll(s));
  const R = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {top: +(b.top + scrollY).toFixed(1), bottom: +(b.bottom + scrollY).toFixed(1), left: +b.left.toFixed(1), right: +b.right.toFixed(1), h: +b.height.toFixed(1), w: +b.width.toFixed(1)}; };
  const top = q('#of-top'), dock = q('#of-dock'), my = q('#of-top .of-mygames'), today = q('#of-top .of-today');
  const dockVis = dock && getComputedStyle(dock).display !== 'none';
  return {
    vh: window.innerHeight, scrollY: Math.round(scrollY),
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    theme: document.documentElement.getAttribute('data-theme'),
    prev: R(q('.hero--hub') || q('.nx-tabbar')),
    oftop: R(top), my: R(my), today: R(today), favrow: R(q('#of-fav-row')),
    line: R(q('#of-today-line')), actions: R(q('#of-actions')),
    coupons: R(q('#of-coupons')), patches: R(q('#of-patches')),
    flow: R(q('#home-flow')), quick: R(q('.hf-quick')), rank: R(q('.hf-rank')),
    tiles: qa('.hf-quick .hero-sc').map(R), chips: R(q('.hf-chips')), search: R(q('.hero--hub .quick-search-field')),
    panel: R(q('#panel-list, #feed-panel, #panel-overview')),
    panelCard: R(q('#panel-list .nx-card, #feed-panel .nx-card, #panel-overview .nx-card')),
    dock: R(dock), dockVis: !!dockVis,
    dockTop: dockVis ? +(dock.getBoundingClientRect().top + scrollY).toFixed(1) : null,
    dockLinks: dock ? qa('#of-dock a').map(a => ({href: a.getAttribute('href'), cur: a.getAttribute('aria-current') === 'page', h: +a.getBoundingClientRect().height.toFixed(1), w: +a.getBoundingClientRect().width.toFixed(1)})) : [],
    bodyPadBottom: parseFloat(getComputedStyle(document.body).paddingBottom) || 0,
    myPad: my ? getComputedStyle(my).padding : '', todayPad: today ? getComputedStyle(today).padding : '',
    h2Size: q('#of-mygames-title') ? getComputedStyle(q('#of-mygames-title')).fontSize : '',
    tabbarH: q('.nx-tabbar') ? +q('.nx-tabbar').getBoundingClientRect().height.toFixed(1) : null,
    cards: top ? Array.from(top.querySelectorAll(':scope > .of-card')).map(x => x.className) : [],
    orderInTop: (() => { if (!my || !today) return false; return !!(my.compareDocumentPosition(today) & Node.DOCUMENT_POSITION_FOLLOWING); })(),
    topBeforeMain: (() => { const n = q('#home-flow') || q('#panel-list, #feed-panel, #panel-overview'); return !!(top && n && (top.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_FOLLOWING)); })(),
    tileHit: qa('.hf-quick .hero-sc').map(a => { const b = a.getBoundingClientRect(); if (b.width < 1 || b.height < 1) return false; const el = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2); return !!(el && (el === a || a.contains(el))); }),
    tileOverDock: qa('.hf-quick .hero-sc').filter(a => { const b = a.getBoundingClientRect(); const dr = dock && dockVis ? dock.getBoundingClientRect() : null; return dr ? b.bottom > dr.top + 0.5 : b.bottom > window.innerHeight + 0.5; }).length,
    dockOverlapBody: (() => { const dr = dock && dockVis ? dock.getBoundingClientRect() : null; if (!dr) return false; return document.documentElement.scrollHeight > document.body.scrollHeight + 4; })(),
    tabsScroll: (() => { const t = q('.nx-tabs'); return t ? t.scrollWidth - t.clientWidth : 0; })(),
    orderOk: (() => { const s = q('.hero--hub .quick-search--inline'), h = q('.hero--hub .hub-hot'), r = q('.hero--hub [data-home-recent]'), f = q('#home-flow'); if (!s || !h || !f) return true; return !!(s.compareDocumentPosition(h) & Node.DOCUMENT_POSITION_FOLLOWING) && !!(h.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING); })(),
  };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


# PR #118 리뷰 — 내 게임 바(전체 + 즐겨찾기) 칩과 .hf-quick/#of-dock 경계 측정.
FAVBAR_JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const qa = (s) => Array.from(document.querySelectorAll(s));
  const R = (el) => { const b = el.getBoundingClientRect(); return {top: +(b.top + scrollY).toFixed(1), bottom: +(b.bottom + scrollY).toFixed(1), left: +b.left.toFixed(1), right: +b.right.toFixed(1), h: +b.height.toFixed(1), w: +b.width.toFixed(1)}; };
  const dock = q('#of-dock');
  const dockVis = !!dock && getComputedStyle(dock).display !== 'none';
  const dr = dockVis ? dock.getBoundingClientRect() : null;
  const chips = qa('#of-fav-row .of-gbtn');
  const last = chips[chips.length - 1] || null;
  const lr = last ? last.getBoundingClientRect() : null;
  const hit = lr ? document.elementFromPoint(lr.left + lr.width / 2, lr.top + lr.height / 2) : null;
  const tiles = qa('.hf-quick .hero-sc');
  return {
    scrollY: Math.round(scrollY),
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    dockTop: dr ? +(dr.top + scrollY).toFixed(1) : null,
    quick: R(q('.hf-quick')),
    oftop: R(q('#of-top')),
    chipCount: chips.length,
    chipRows: new Set(chips.map(c => Math.round(c.getBoundingClientRect().top))).size,
    chips: chips.map(c => ({text: (c.innerText || '').trim(), href: c.getAttribute('href'), ...R(c)})),
    last: last ? {
      text: (last.innerText || '').trim(), href: last.getAttribute('href'), ...R(last),
      center: {x: lr.left + lr.width / 2, y: lr.top + lr.height / 2},
      aboveDock: dr ? lr.bottom <= dr.top + 0.5 : false,
      inViewport: lr.top >= 0 && lr.bottom <= window.innerHeight + 0.5,
      hit: !!(hit && (hit === last || last.contains(hit))),
    } : null,
    tiles: tiles.map(a => ({...R(a), hit: (() => { const b = a.getBoundingClientRect(); const el = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2); return !!(el && (el === a || a.contains(el))); })()})),
    tileOverDock: tiles.filter(a => { const b = a.getBoundingClientRect(); const d = dockVis ? dock.getBoundingClientRect() : null; return d ? b.bottom > d.top + 0.5 : b.bottom > window.innerHeight + 0.5; }).length,
  };
}"""


def serve() -> tuple[socketserver.TCPServer, str]:
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def seed_js(route: str, theme: str, favs: str | None, recent: str | None) -> str:
    items: dict[str, str] = {"nexa:onboarded:v1": json.dumps({"v": 1}), "nexa:theme:v1": theme}
    if favs is not None:
        items["nexa:favs:v1"] = favs
    if recent is not None:
        items["nexa:recent-search:v1"] = recent
    for key in TOOL_THEME_KEY.values():
        items[key] = theme
    return "(() => { const s=%s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(items)


def main() -> int:
    if not DIST.exists():
        print("dist/ 가 없습니다. 먼저 python3 scripts/build.py --clean 을 실행하세요.", file=sys.stderr)
        return 1
    srv, base = serve()
    problems: list[str] = []
    checks = 0

    def ok(cond: bool, msg: str) -> None:
        nonlocal checks
        checks += 1
        if not cond:
            problems.append(msg)

    def new_page(browser, route: str, name: str, *, theme: str, w: int, h: int, favs: str | None, recent: str | None,
                 wait: str = "networkidle"):
        ctx = browser.new_context(viewport={"width": w, "height": h})
        ctx.add_init_script(seed_js(route, theme, favs, recent))
        pg = ctx.new_page()
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errors.append("console:" + m.text)
              if m.type == "error" and "Failed to load resource" not in m.text else None)
        pg.on("response", lambda r: errors.append(f"http {r.status} {r.url}")
              if r.status >= 400 and "giscus.app" not in r.url else None)
        pg.goto(f"{base}/{route}", wait_until=wait)
        pg.wait_for_timeout(350)
        if theme == "dark" and name not in TOOL_THEME_KEY:
            pg.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
            pg.wait_for_timeout(300)
        return ctx, pg, errors

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            consistency: dict[str, dict] = {}

            # ==================================================== 1·2·3. 6개 경로 × 2크기 × 2테마 × 즐겨찾기 유/무
            for theme in ("light", "dark"):
                for label, w, h in (("390x844", 390, 844), ("1280x800", 1280, 800)):
                    for route, name, is_home, dock_cur in SCREENS:
                        for mode in ("fav", "new"):
                            favs = FAVS if mode == "fav" else None
                            recent = RECENT if (mode == "fav" and is_home) else None
                            ctx, pg, errors = new_page(browser, route, name, theme=theme, w=w, h=h, favs=favs, recent=recent)
                            inf = pg.evaluate(INFO_JS, name)
                            tag = f"{name} {theme} {label} {mode}"
                            ok(not errors, f"[1] {tag} 콘솔/리소스 오류: {errors[:3]}")
                            ok(inf["overflowX"] == 0, f"[1] {tag} 가로 넘침 {inf['overflowX']}px")
                            ok(inf["cards"] == ["of-card of-mygames", "of-card of-today"], f"[1] {tag} 카드 순서 오류: {inf['cards']}")
                            ok(inf["orderInTop"], f"[1] {tag} 내 게임 바 → 오늘 핵심 순서 아님")
                            ok(inf["topBeforeMain"], f"[1] {tag} #of-top 이 본문보다 뒤에 있음")
                            if w == 390:
                                ok(inf["dockVis"], f"[1] {tag} 390 하단 이동 바 숨김")
                                ok(inf["dockTop"] is not None and inf["dock"] is not None, f"[1] {tag} 하단 바 측정 불가")
                                ok(inf["dockLinks"] and all(44 <= l["h"] <= 54 for l in inf["dockLinks"]),
                                   f"[1] {tag} 하단 바 터치 타깃 44~54px 위반: {[(l['h']) for l in inf['dockLinks']]}")
                                ok(all(l["h"] >= 44 for l in inf["dockLinks"]), f"[1] {tag} 하단 바 44px 미만")
                                cur = [l["href"] for l in inf["dockLinks"] if l["cur"]]
                                ok(cur == [dock_cur], f"[1] {tag} 하단 바 현재 탭 오류: {cur} (기대 {dock_cur})")
                                ok(inf["bodyPadBottom"] >= 62, f"[1] {tag} 본문 하단 여백 부족: {inf['bodyPadBottom']}")
                                ok(inf["tabsScroll"] <= 1, f"[1] {tag} 탭바 가로 스크롤 {inf['tabsScroll']}px")
                                bad_touch = pg.evaluate(TOUCH_JS)
                                ok(not bad_touch, f"[1] {tag} 44px 미만 조작: {bad_touch[:5]}")
                                bad_contrast = pg.evaluate(CONTRAST_JS)
                                ok(not bad_contrast, f"[1] {tag} 대비 4.5:1/11.5px 미만: {bad_contrast[:5]}")
                                if theme == "light":
                                    ok(inf["theme"] == "light", f"[1] {tag} 밝은 테마 적용 오류: {inf['theme']}")
                                else:
                                    ok(inf["theme"] == "dark", f"[1] {tag} 어두운 테마 적용 오류: {inf['theme']}")
                            else:
                                ok(not inf["dockVis"], f"[1] {tag} 1280 하단 이동 바 노출")
                                ok(inf["theme"] in (theme, None), f"[1] {tag} 테마 오류({inf['theme']})")

                            if w == 390:
                                # ── 첫 화면(390×844) 핵심 노출: 하단 바(#of-dock) 위까지 ──
                                cover = inf["dockTop"] if inf["dockTop"] is not None else h
                                ok(inf["oftop"]["bottom"] <= cover + 0.5, f"[2] {tag} #of-top 하단({inf['oftop']['bottom']})이 하단 바({cover}) 아래")
                                ok(inf["favrow"]["bottom"] <= cover + 0.5, f"[2] {tag} 내 게임 바가 첫 화면 밖")
                                ok(inf["actions"]["bottom"] <= cover + 0.5, f"[2] {tag} 오늘 핵심 주요 액션이 첫 화면 밖")
                                if is_home:
                                    ok(inf["search"]["bottom"] <= cover + 0.5, f"[2] {tag} 검색창이 첫 화면 밖")
                                    ok(inf["quick"] is not None and inf["quick"]["bottom"] <= cover + 0.5,
                                       f"[2] {tag} 빠른 이동(.hf-quick) 하단 {inf['quick']['bottom'] if inf['quick'] else None} > 하단 바 위 {cover}")
                                    ok(inf["quick"]["bottom"] <= h, f"[2] {tag} 빠른 이동이 844px 밖: {inf['quick']['bottom']}")
                                    ok(inf["tiles"] and len(inf["tiles"]) == 4 and all(t["bottom"] <= cover + 0.5 for t in inf["tiles"]),
                                       f"[2] {tag} 빠른 이동 타일이 하단 바에 가림/첫 화면 밖: {[t['bottom'] for t in inf['tiles']]}")
                                    ok(inf["tiles"] and all(t["h"] >= 44 for t in inf["tiles"]), f"[2] {tag} 빠른 이동 타일 44px 미만")
                                    ok(inf["chips"] is None or inf["chips"]["bottom"] <= cover + 0.5, f"[2] {tag} 빠른 칩이 하단 바에 가림")
                                    if mode == "fav":
                                        ok(inf["tileHit"] and all(inf["tileHit"]), f"[2] {tag} 타일이 다른 요소에 가려짐: {inf['tileHit']}")
                                        ok(inf["tileOverDock"] == 0, f"[2] {tag} 타일이 하단 바와 겹침")
                                else:
                                    ok(inf["panel"] is not None and inf["panel"]["top"] <= h - 1,
                                       f"[2] {tag} 본문 패널 시작 {inf['panel']['top'] if inf['panel'] else None} > 첫 화면")
                                    ok(inf["panel"] is not None and inf["panel"]["top"] <= cover,
                                       f"[2] {tag} 본문 패널이 하단 바에 가림")
                                    ok(inf["panelCard"] is not None and inf["panelCard"]["top"] <= h - 1,
                                       f"[2] {tag} 본문 첫 카드가 첫 화면에 안 들어옴")
                                    ok(inf["line"]["bottom"] <= cover + 0.5, f"[2] {tag} 오늘 요약이 첫 화면 밖")
                            else:
                                # ── 1280×800: 화면 하단 기준 ──
                                if is_home and mode == "fav":
                                    ok(inf["quick"]["bottom"] <= h, f"[2] {tag} 1280 빠른 이동 하단 {inf['quick']['bottom']} > 800")
                                    ok(inf["rank"]["left"] < inf["quick"]["left"] and abs(inf["rank"]["top"] - inf["quick"]["top"]) <= 4,
                                       f"[2] {tag} 1280 랭킹·빠른 이동 2열 배치 오류: rank={inf['rank']} quick={inf['quick']}")
                                    ok(inf["quick"]["bottom"] <= h and all(t["bottom"] <= h for t in inf["tiles"]),
                                       f"[2] {tag} 1280 빠른 이동 타일이 화면 밖")

                            if w == 390 and theme == "light" and mode == "fav":
                                consistency.setdefault(route, inf)
                            ctx.close()

            # ==================================================== 3. 4화면 순서·간격 일관성 (390×844 라이트·즐겨찾기 있음)
            ref = consistency["ko/"]
            gap_prev = round(ref["oftop"]["top"] - ref["prev"]["bottom"], 1)
            gap_cards = round(ref["today"]["top"] - ref["my"]["bottom"], 1)
            gap_next = round(ref["flow"]["top"] - ref["oftop"]["bottom"], 1)
            dock_h = ref["dock"]["h"]
            for route, name, is_home, _ in SCREENS:
                inf = consistency[route]
                tag = f"[3] {name}"
                ok(abs((inf["oftop"]["top"] - inf["prev"]["bottom"]) - gap_prev) <= 1.0,
                   f"{tag} 헤더/히어로 → #of-top 간격 {round(inf['oftop']['top'] - inf['prev']['bottom'], 1)} ≠ {gap_prev}")
                ok(abs((inf["today"]["top"] - inf["my"]["bottom"]) - gap_cards) <= 1.0,
                   f"{tag} 내 게임 → 오늘 핵심 간격 {round(inf['today']['top'] - inf['my']['bottom'], 1)} ≠ {gap_cards}")
                nxt = inf["flow"] if is_home else inf["panel"]
                ok(abs((nxt["top"] - inf["oftop"]["bottom"]) - gap_next) <= 1.0,
                   f"{tag} 오늘 핵심 → 본문 간격 {round(nxt['top'] - inf['oftop']['bottom'], 1)} ≠ {gap_next}")
                ok(inf["myPad"] == ref["myPad"], f"{tag} 내 게임 카드 패딩 {inf['myPad']} ≠ {ref['myPad']}")
                ok(inf["todayPad"] == ref["todayPad"], f"{tag} 오늘 핵심 카드 패딩 {inf['todayPad']} ≠ {ref['todayPad']}")
                ok(inf["h2Size"] == ref["h2Size"], f"{tag} 카드 제목 크기 {inf['h2Size']} ≠ {ref['h2Size']}")
                ok(abs(inf["dock"]["h"] - dock_h) <= 0.5, f"{tag} 하단 바 높이 {inf['dock']['h']} ≠ {dock_h}")
                ok(inf["bodyPadBottom"] == ref["bodyPadBottom"], f"{tag} 본문 하단 여백 {inf['bodyPadBottom']} ≠ {ref['bodyPadBottom']}")
                ok(abs(inf["oftop"]["w"] - ref["oftop"]["w"]) <= 0.5 and abs(inf["oftop"]["left"] - ref["oftop"]["left"]) <= 0.5,
                   f"{tag} #of-top 폭/위치 {inf['oftop']['w']},{inf['oftop']['left']} ≠ {ref['oftop']['w']},{ref['oftop']['left']}")
                if not is_home:
                    ok(inf["tabbarH"] is not None and inf["tabbarH"] <= 50, f"{tag} 컴팩트 탭바 높이 {inf['tabbarH']} > 50")
                else:
                    ok(inf["orderOk"], f"{tag} 홈 검색 → 인기 검색 → 홈 흐름 문서 순서 오류")
            ok(gap_prev == 8, f"[3] 헤더 → 내 게임 바 간격 {gap_prev} ≠ 8")
            ok(gap_cards == 8, f"[3] 내 게임 → 오늘 핵심 간격 {gap_cards} ≠ 8")
            ok(gap_next == 8, f"[3] 오늘 핵심 → 본문 간격 {gap_next} ≠ 8")

            # ==================================================== 5. PR #117 리뷰 기준 — 스크롤 없이 빠른 이동 클릭
            for theme in ("light", "dark"):
                for mode in ("fav", "new"):
                    favs = FAVS if mode == "fav" else None
                    recent = RECENT if mode == "fav" else None
                    ctx, pg, errors = new_page(browser, "ko/", "ko", theme=theme, w=390, h=844, favs=favs, recent=recent)
                    tag = f"[5] ko {theme} {mode}"
                    inf = pg.evaluate(INFO_JS, "ko")
                    ok(inf["scrollY"] == 0, f"{tag} 초기 스크롤이 0이 아님: {inf['scrollY']}")
                    ok(inf["quick"]["bottom"] <= inf["dockTop"], f"{tag} 빠른 이동이 하단 바 위가 아님: {inf['quick']['bottom']} > {inf['dockTop']}")
                    ok(all(inf["tileHit"]), f"{tag} 빠른 이동 타일이 가려져 있음: {inf['tileHit']}")
                    ok(inf["tileOverDock"] == 0, f"{tag} 빠른 이동 타일이 하단 바에 겹침")
                    # 마우스로 타일 중심을 실제 클릭 — 스크롤을 하지 않고 /codes/ 로 이동해야 합니다.
                    rect = pg.evaluate("""() => { const a = document.querySelector('.hf-quick [data-hero-shortcut="codes"]'); const b = a.getBoundingClientRect(); return {x: b.left + b.width / 2, y: b.top + b.height / 2, bottom: b.bottom, h: b.height}; }""")
                    ok(rect["h"] >= 44 and rect["bottom"] <= inf["dockTop"], f"{tag} 쿠폰 타일이 하단 바 위/44px 이상이 아님: {rect}")
                    pg.mouse.click(rect["x"], rect["y"])
                    try:
                        pg.wait_for_url("**/codes/**", wait_until="domcontentloaded", timeout=8000)
                    except Exception:
                        pass
                    ok("/codes/" in pg.url, f"{tag} 타일 클릭으로 /codes/ 이동 실패: {pg.url}")
                    ok(not errors, f"{tag} 오류: {errors[:3]}")
                    ctx.close()

            # ==================================================== 6. PR #118 리뷰 기준 — 즐겨찾기 6·7·12개 (KST 2026-12-21 20:40)
            # 실버 쿠폰 1 + 패치 2건이 함께 보이는 시각으로 고정하고, 라이트/다크 390×844 한국어 홈을 검증합니다.
            AT_118 = datetime(2026, 12, 21, 20, 40, 0, tzinfo=KST)
            for fav_label, fav_json in (("6", FAVS), ("7", FAVS_SEVEN), ("12", FAVS_TWELVE)):
                for theme in ("light", "dark"):
                    ctx = browser.new_context(viewport={"width": 390, "height": 844}, timezone_id="Asia/Seoul", locale="ko-KR")
                    ctx.add_init_script(seed_js("ko/", theme, fav_json, RECENT))
                    pg = ctx.new_page()
                    errors = []
                    pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
                    pg.on("console", lambda m: errors.append("console:" + m.text)
                          if m.type == "error" and "Failed to load resource" not in m.text else None)
                    pg.on("response", lambda r: errors.append(f"http {r.status} {r.url}")
                          if r.status >= 400 and "giscus.app" not in r.url else None)
                    pg.clock.install(time=AT_118)
                    pg.clock.pause_at(AT_118)
                    pg.goto(f"{base}/ko/", wait_until="networkidle")
                    pg.wait_for_timeout(250)
                    if theme == "dark":
                        pg.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
                        pg.wait_for_timeout(200)
                    tag = f"[6] ko {theme} fav{fav_label}"
                    inf = pg.evaluate(FAVBAR_JS)
                    ok(not errors, f"{tag} 콘솔/리소스 오류: {errors[:3]}")
                    ok(inf["scrollY"] == 0, f"{tag} 초기 스크롤이 0이 아님: {inf['scrollY']}")
                    ok(inf["overflowX"] == 0, f"{tag} 가로 넘침 {inf['overflowX']}px")
                    ok(inf["chipCount"] == int(fav_label) + 1, f"{tag} 내 게임 바 칩 수 {inf['chipCount']} (기대 {int(fav_label) + 1})")
                    ok(all(c["h"] >= 44 and c["w"] >= 44 for c in inf["chips"]),
                       f"{tag} 내 게임 바 칩 44px 미만: {[(c['text'], c['w'], c['h']) for c in inf['chips'] if c['h'] < 44 or c['w'] < 44]}")
                    ok(inf["dockTop"] is not None, f"{tag} 하단 바 측정 불가")
                    ok(inf["quick"]["bottom"] <= inf["dockTop"] + 0.5,
                       f"{tag} 빠른 이동(.hf-quick) 하단 {inf['quick']['bottom']} > 하단 바 상단 {inf['dockTop']}")
                    ok(inf["quick"]["bottom"] <= 844, f"{tag} 빠른 이동이 844px 밖: {inf['quick']['bottom']}")
                    ok(inf["last"] is not None and inf["last"]["h"] >= 44 and inf["last"]["w"] >= 44,
                       f"{tag} 마지막 칩 44px 미만: {inf['last']}")
                    ok(inf["last"] is not None and inf["last"]["aboveDock"],
                       f"{tag} 마지막 칩이 하단 바에 가림: {inf['last']}")
                    ok(inf["last"] is not None and inf["last"]["inViewport"],
                       f"{tag} 마지막 칩이 첫 화면 밖: {inf['last']}")
                    ok(inf["last"] is not None and inf["last"]["hit"],
                       f"{tag} 마지막 칩이 다른 요소에 가려짐: {inf['last']}")
                    ok(len(inf["tiles"]) == 4 and all(t["h"] >= 44 and t["hit"] for t in inf["tiles"]),
                       f"{tag} 빠른 이동 타일 44px/가림 오류: {inf['tiles']}")
                    ok(inf["tileOverDock"] == 0, f"{tag} 빠른 이동 타일이 하단 바와 겹침")
                    # 스크롤하지 않은 상태에서 마지막 칩 중심을 실제 클릭 → 해당 게임 허브로 이동.
                    last_rect = inf["last"]
                    pg.mouse.click(last_rect["center"]["x"], last_rect["center"]["y"])
                    try:
                        pg.wait_for_url("**" + last_rect["href"], wait_until="domcontentloaded", timeout=8000)
                    except Exception:
                        pass
                    ok(last_rect["href"] in pg.url, f"{tag} 마지막 칩 '{last_rect['text']}' 클릭으로 이동 실패: {pg.url}")
                    ok(not errors, f"{tag} 이동 후 오류: {errors[:3]}")
                    ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    if problems:
        print("\n".join("FAIL " + x for x in problems[:60]))
        print(f"\n{checks} checks, {len(problems)} failed")
        return 1
    print(f"071-E mobile one-hand browser tests OK ({checks} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
