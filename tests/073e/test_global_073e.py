#!/usr/bin/env python3
"""073-E 전 화면 하단 이동 바 · 오늘 핵심 순서 통일 + 모바일(390×844) · 데스크톱(1280×800) 스크롤 0 가시성.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \\
      python3 tests/073e/test_global_073e.py

dist/ 를 로컬 HTTP 서버로 열어 Playwright Chromium 으로 검증합니다.
  A) 전 화면 하단 이동 바(#of-dock) 규격 통일 —
     홈(ko/en/zh-hant) · codes · calendar · feed · MY · 독립 게임 허브 10종 ·
     registry 게임 홈 4종(en·zh 포함) · registry 게임 도구 3종:
     링크/아이콘/라벨/순서(홈·일정·피드·MY·코드), 언어 prefix, 활성 항목(aria-current="page" + .is-active),
     링크 높이 52px(바 전체 53px), 가로 넘침 0, 터치 44px, 390 표시/1280 숨김.
  B) 전 화면 '오늘 핵심' 순서 통일 —
     내 게임 바 → 오늘 핵심(헤더 → 오늘 요약 → 연결/필터 → 오늘 마감 쿠폰 → 임박 패치·점검).
  C) 390×844 · 1280×800 첫 화면 스크롤 0 가시성 (KST 2026-12-21 20:40 · 실버 쿠폰 1 + 패치 2건) —
     홈 3개 언어 · calendar · feed · MY · codes · 대표 게임 허브(lol·genshin·wuwa·arc-raiders·tft·
     silver-palace·maplestory·sts2·pokemon) · registry 게임 홈(ananta·palworld-mobile·gta-6·dednet):
     즐겨찾기 0/6/7/12개에서 내 게임 바 + 오늘 핵심(요약·마감 쿠폰·임박 패치) + 화면별 첫 핵심 블록이
     #of-dock 위(390) 또는 800px 안(1280)에 들어오고, 068-E 도구 화면 '내 게임만' 쿠폰 스펙과
     069-E 홈 .hf-quick 첫 화면 가시성은 그대로입니다.
  D) 390×844 라이트/다크: 대비 4.5:1 이상 · 글자 11.5px 이상 · 터치 44px 이상 · 가로 넘침 0 · 콘솔 오류 0.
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
KST = timezone(timedelta(hours=9))
AT = datetime(2026, 12, 21, 20, 40, 0, tzinfo=KST)

FAVS_SIX = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"},
])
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
FAVS = {"0": None, "6": FAVS_SIX, "7": FAVS_SEVEN, "12": FAVS_TWELVE}
RECENT = json.dumps(["명조 4.0", "원신"])
TOOL_THEME_KEY = {"calendar": "nexa:cal:theme", "feed": "nexa:feed:theme", "my": "nexa:my:theme"}

# ── 전 화면 하단 바 규격 검사 대상 (경로, 언어, 기대 활성 링크) ──
# 활성 규칙은 070-E dockHtml 그대로: 언어 홈(/ko/·/en/·/zh-hant/)과 registry 게임 홈(page=home)은 홈,
# codes/calendar/feed/my 는 자기 자신, 독립 게임 허브·registry 도구 화면은 도크에 해당 항목이 없어 활성 없음.
DOCK_PAGES = [
    ("ko/", "ko", "/ko/"),
    ("en/", "en", "/en/"),
    ("zh-hant/", "zh-Hant", "/zh-hant/"),
    ("codes/", "ko", "/codes/"),
    ("calendar/", "ko", "/calendar/"),
    ("feed/", "ko", "/feed/"),
    ("my/", "ko", "/my/"),
    ("lol/", "ko", None),
    ("pokemon/", "ko", None),
    ("tft/", "ko", None),
    ("silver-palace/", "ko", None),
    ("wuwa/", "ko", None),
    ("genshin/", "ko", None),
    ("starrail/", "ko", None),
    ("arc-raiders/", "ko", None),
    ("maplestory/", "ko", None),
    ("sts2/", "ko", None),
    ("ko/ananta/", "ko", "/ko/"),
    ("ko/palworld-mobile/", "ko", "/ko/"),
    ("ko/gta-6/", "ko", "/ko/"),
    ("ko/dednet/", "ko", "/ko/"),
    ("en/ananta/", "en", "/en/"),
    ("en/palworld-mobile/", "en", "/en/"),
    ("en/gta-6/", "en", "/en/"),
    ("en/dednet/", "en", "/en/"),
    ("zh-hant/ananta/", "zh-Hant", "/zh-hant/"),
    ("zh-hant/palworld-mobile/", "zh-Hant", "/zh-hant/"),
    ("zh-hant/gta-6/", "zh-Hant", "/zh-hant/"),
    ("zh-hant/dednet/", "zh-Hant", "/zh-hant/"),
    ("ko/ananta/characters/", "ko", None),
    ("ko/ananta/map/", "ko", None),
    ("ko/ananta/tools/calculator/", "ko", None),
]

DOCK_LABELS = {
    "ko": ["홈", "일정", "피드", "MY", "코드"],
    "en": ["Home", "Calendar", "Feed", "MY", "Codes"],
    "zh-Hant": ["首頁", "行程", "動態", "MY", "兌換碼"],
}
DOCK_ARIA = {"ko": "빠른 이동", "en": "Quick navigation", "zh-Hant": "快速導覽"}
LANG_HOME = {"ko": "/ko/", "en": "/en/", "zh-Hant": "/zh-hant/"}

# ── 첫 화면 스크롤 0 가시성 검사 대상 (경로, 종류, 첫 핵심 블록 셀렉터) ──
# 종류: home · tool · codes · hub · registry
AUDIT_PAGES = [
    ("ko/", "home", ".hf-quick"),
    ("en/", "home", ".hf-quick"),
    ("zh-hant/", "home", ".hf-quick"),
    ("calendar/", "tool", "#panel-list .nx-card"),
    ("feed/", "tool", "#feed-panel .nx-card"),
    ("my/", "tool", "#panel-overview .nx-card"),
    ("codes/", "codes", "#co-list li"),
    ("lol/", "hub", "#view-mayhem .card"),
    ("pokemon/", "hub", "#view-rank .card"),
    ("tft/", "hub", "#view-decks .nx-card"),
    ("silver-palace/", "hub", "#tab-roster"),
    ("wuwa/", "hub", "#panel-roster .nx-card"),
    ("genshin/", "hub", "#panel-roster .nx-card"),
    ("starrail/", "hub", "#panel-roster .nx-card"),
    ("arc-raiders/", "hub", "#weapons-table"),
    ("maplestory/", "hub", "#view-jobs .nx-card"),
    ("sts2/", "hub", "#view-cards .nx-card"),
    ("ko/ananta/", "registry", "#main .nx-grid--2, #main .nx-panel"),
    ("ko/palworld-mobile/", "registry", ".know-list"),
    ("ko/gta-6/", "registry", "#main .nx-grid--2, #main .nx-panel"),
    ("ko/dednet/", "registry", ".know-list"),
]
# 대표 화면은 즐겨찾기 0/6/7/12개 전부, 나머지는 6개(그리고 fav 0 폴백 확인)로 검사합니다.
FULL_FAV_PAGES = {"ko/", "en/", "zh-hant/", "calendar/", "feed/", "my/", "codes/",
                  "lol/", "genshin/", "wuwa/", "arc-raiders/", "ko/ananta/"}
HUB_TITLE_SEL = (".wu-hero h1, .gi-hero h1, .sr-hero h1, .nx-strip h1, .strip h1, .hero--upcoming h1")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError):
            pass


def serve() -> tuple[socketserver.TCPServer, str]:
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def silver_pre_expiry_route(ctx) -> None:
    """074-E(#125)로 운영 데이터의 SILVERPALACE1214 가 EXPIRED 로 강등된 뒤에도,
    쿠폰 노출을 전제하는 이 브라우저 검사에서만 만료 전 테스트 데이터를 주입합니다.
    운영 데이터 파일과 만료 기준은 그대로 두고, 테스트 브라우저가 받는 응답만 바꿉니다."""
    def handler(route):
        resp = route.fetch()
        lines = resp.text().split("\n")
        entry = None
        for i, line in enumerate(lines):
            if '"code": "SILVERPALACE1214"' in line and '"s": "dead"' in line:
                entry = lines.pop(i)
                break
        if entry is not None:
            entry = entry.replace('"s": "dead"', '"s": "official"', 1)
            for i, line in enumerate(lines):
                if line.strip().startswith("var ACTIVE = ["):
                    lines.insert(i + 1, entry)
                    break
        route.fulfill(response=resp, body="\n".join(lines))
    ctx.route("**/assets/js/nexa-shared-data.js*", handler)


def seed_js(theme: str, favs: str | None, is_home: bool) -> str:
    items: dict[str, str] = {"nexa:onboarded:v1": json.dumps({"v": 1}), "nexa:theme:v1": theme}
    if favs is not None:
        items["nexa:favs:v1"] = favs
    if is_home:
        items["nexa:recent-search:v1"] = RECENT
    for key in TOOL_THEME_KEY.values():
        items[key] = theme
    return "(() => { const s=%s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(items)


DOCK_JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const qa = (s) => Array.from(document.querySelectorAll(s));
  const dock = q('#of-dock');
  if (!dock) return {missing: true};
  const cs = getComputedStyle(dock);
  const links = qa('#of-dock a').map(a => {
    const b = a.getBoundingClientRect();
    const svg = a.querySelector('svg');
    const lcs = getComputedStyle(a);
    return {
      href: a.getAttribute('href'), label: (a.innerText || '').trim(),
      cur: a.getAttribute('aria-current') === 'page',
      cls: (a.getAttribute('class') || '').trim(),
      data: a.getAttribute('data-of-dock'),
      h: +b.height.toFixed(2), w: +b.width.toFixed(2), top: +b.top.toFixed(1),
      svgCount: a.querySelectorAll('svg').length,
      svgHtml: svg ? svg.outerHTML : '', svgW: svg ? +svg.getBoundingClientRect().width.toFixed(1) : 0,
      fs: parseFloat(lcs.fontSize), color: lcs.color, bg: lcs.backgroundColor,
      borderTopW: lcs.borderTopWidth, shadow: lcs.boxShadow, fontWeight: lcs.fontWeight,
    };
  });
  return {
    missing: false, display: cs.display, vh: window.innerHeight, h: +dock.getBoundingClientRect().height.toFixed(2),
    top: +dock.getBoundingClientRect().top.toFixed(1), bottom: +dock.getBoundingClientRect().bottom.toFixed(1),
    aria: dock.getAttribute('aria-label') || '', overflow: dock.scrollWidth - dock.clientWidth,
    links, docOverflow: document.documentElement.scrollWidth - window.innerWidth,
    dockInBody: !!dock.closest('body'),
  };
}"""

TOP_JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const qa = (s) => Array.from(document.querySelectorAll(s));
  const R = (el) => {
    if (!el) return null;
    const b = el.getBoundingClientRect();
    return { t: +(b.top + scrollY).toFixed(1), b: +(b.bottom + scrollY).toFixed(1),
             l: +b.left.toFixed(1), r: +b.right.toFixed(1), h: +b.height.toFixed(1), w: +b.width.toFixed(1) };
  };
  const hit = (el, frac = 0.3) => {
    if (!el) return false;
    const b = el.getBoundingClientRect();
    if (b.width < 1 || b.height < 1) return false;
    const x = Math.min(window.innerWidth - 1, Math.max(0, b.left + b.width / 2));
    const y = Math.min(window.innerHeight - 1, Math.max(0, b.top + Math.min(b.height * frac, 20)));
    const at = document.elementFromPoint(x, y);
    return !!(at && (at === el || el.contains(at) || at.contains(el)));
  };
  const top = q('#of-top');
  if (!top) return {missing: true};
  const sections = Array.from(top.children);
  const mygames = q('#of-top > .of-mygames');
  const today = q('#of-top > .of-today');
  const kids = today ? Array.from(today.children) : [];
  const kidInfo = kids.map((el) => ({
    tag: el.tagName.toLowerCase(), id: el.id || '', cls: String(el.className || ''),
    hidden: !!el.hidden || getComputedStyle(el).display === 'none',
    box: R(el),
  }));
  // 오늘 핵심 블록 순서(헤더 → 요약 → 연결/필터 → 쿠폰 → 패치)
  const orderIds = kids.map((el) => el.id || (String(el.className).split(' ')[0] || ''));
  // mygames → today 문서 순서
  const myBeforeToday = !!(mygames && today && (mygames.compareDocumentPosition(today) & Node.DOCUMENT_POSITION_FOLLOWING));
  const orderInTop = sections.map((el) => String(el.className).replace(/\s+/g, ' ').trim());
  const todayCS = today ? getComputedStyle(today) : null;
  const bg = todayCS ? (todayCS.backgroundColor || '') : '';
  const m = bg.match(/rgba?\(([^)]+)\)/);
  let bgAvg = null;
  if (m) { const p = m[1].split(',').map(parseFloat); bgAvg = Math.round((p[0] + p[1] + p[2]) / 3); }
  const dock = q('#of-dock');
  const dockVis = !!dock && getComputedStyle(dock).display !== 'none';
  const dockTop = dockVis ? +(dock.getBoundingClientRect().top + scrollY).toFixed(1) : null;
  const couponRows = qa('#of-coupons a.of-coupon');
  const patchRows = qa('#of-patches a.of-patch');
  const favChips = qa('#of-fav-row .of-gbtn');
  return {
    missing: false, scrollY: Math.round(scrollY), vw: window.innerWidth, vh: window.innerHeight,
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    theme: document.documentElement.getAttribute('data-theme'),
    dockVis, dockTop, bgAvg,
    top: R(top), my: R(mygames), today: R(today),
    orderInTop, myBeforeToday, kids: kidInfo, orderIds,
    head: R(q('.of-today > .of-head')), title: (q('#of-today-title') || {}).innerText || '',
    line: R(q('#of-today-line')), lineText: (q('#of-today-line') || {}).innerText || '',
    controls: R(q('.of-today > .of-controls')), actions: R(q('#of-actions')),
    coupons: R(q('#of-coupons')), patches: R(q('#of-patches')),
    couponsHidden: q('#of-coupons') ? q('#of-coupons').hidden : true,
    patchesHidden: q('#of-patches') ? q('#of-patches').hidden : true,
    couponText: q('#of-coupons') ? q('#of-coupons').innerText : '',
    patchText: q('#of-patches') ? q('#of-patches').innerText : '',
    couponRows: couponRows.map((a) => ({ ...R(a), hit: hit(a, 0.5) })),
    patchRows: patchRows.map((a) => ({ ...R(a), hit: hit(a, 0.5) })),
    favCount: q('#of-fav-count') ? q('#of-fav-count').innerText.trim() : '',
    favChips: favChips.map((c) => ({ ...R(c), hit: hit(c, 0.5), h: +c.getBoundingClientRect().height.toFixed(1) })),
    firstBlock: R(q('__FIRST__')),
    firstHit: hit(q('__FIRST__'), 0.15),
    hubTitle: R(q('__HUBTITLE__')),
    hubTitleText: (q('__HUBTITLE__') || {}).innerText || '',
    heroBox: (() => { const el = q('__HERO__'); return el ? R(el) : null; })(),
    sortOk: !!top && (() => {
      const after = top.nextElementSibling;
      return !!after;
    })(),
  };
}"""

CONTRAST_JS = r"""(roots) => {
  function parseRGB(s){ let m=s.match(/rgba?\(([^)]+)\)/); if(m){ const p=m[1].split(',').map(x=>parseFloat(x)); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; } m=s.match(/color\(srgb\s+([^)]+)\)/); if(m){ const p=m[1].split(/[\s\/]+/).map(x=>parseFloat(x)); return {r:p[0]*255,g:p[1]*255,b:p[2]*255,a:p.length>3?p[3]:1}; } return null; }
  function lum(c){ const f=(v)=>{v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); }
  function bgOf(el){ let e=el; while(e){ const c=parseRGB(getComputedStyle(e).backgroundColor); if(c && c.a>0.95) return c; e=e.parentElement; } return {r:255,g:255,b:255,a:1}; }
  const list = (roots || []).map(s => document.querySelector(s)).filter(Boolean);
  const out = [];
  for (const root of list) {
    if (getComputedStyle(root).display === 'none') continue;
    for (const el of root.querySelectorAll('*')) {
      const hasText = Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent.trim());
      if (!hasText) continue;
      const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
      const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      if (el.closest('[hidden]') || el.closest('.cover-fallback')) continue;
      const fg = parseRGB(cs.color), bg = bgOf(el); if (!fg || !bg) continue;
      const l1 = lum(fg), l2 = lum(bg); const ratio = (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);
      const fs = parseFloat(cs.fontSize);
      if (ratio < 4.5 || fs < 11.5) out.push({t:(el.textContent||'').trim().slice(0,26), cls:String(el.className).slice(0,32), fs, ratio:+ratio.toFixed(2)});
    }
  }
  return out.slice(0, 10);
}"""

TOUCH_JS = r"""(roots) => {
  const list = (roots || []).map(s => document.querySelector(s)).filter(Boolean);
  const bad = [];
  for (const root of list) {
    if (getComputedStyle(root).display === 'none') continue;
    for (const n of root.querySelectorAll('a, button')) {
      const r = n.getBoundingClientRect(); if (!r.width || !r.height) continue;
      const cs = getComputedStyle(n); if (cs.visibility === 'hidden' || cs.display === 'none') continue;
      if (n.closest('[hidden]') || n.closest('.cover-fallback') || n.disabled) continue;
      if (r.height < 44 - 0.5 || r.width < 44 - 0.5) bad.push({t:(n.innerText||n.getAttribute('aria-label')||'').trim().slice(0,20), w:Math.round(r.width), h:Math.round(r.height)});
    }
  }
  return bad.slice(0, 12);
}"""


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

    def inside(r, cover, vw) -> bool:
        return (r is not None and r["t"] >= -0.5 and r["b"] <= cover + 0.5
                and r["l"] >= -0.5 and r["r"] <= vw + 0.5)

    def new_page(browser, route: str, *, theme: str, w: int, h: int, favs: str | None,
                 is_home: bool = False, wait: str = "domcontentloaded"):
        ctx = browser.new_context(viewport={"width": w, "height": h}, timezone_id="Asia/Seoul", locale="ko-KR")
        silver_pre_expiry_route(ctx)
        ctx.add_init_script(seed_js(theme, favs, is_home))
        pg = ctx.new_page()
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errors.append("console:" + m.text)
              if m.type == "error" and "Failed to load resource" not in m.text else None)
        pg.on("response", lambda r: errors.append(f"http {r.status} {r.url}")
              if r.status >= 400 and "giscus.app" not in r.url else None)
        pg.clock.install(time=AT)
        pg.clock.pause_at(AT)
        pg.goto(f"{base}/{route}", wait_until=wait)
        pg.wait_for_timeout(500)
        if theme == "dark" and route.split("/")[0] not in ("calendar", "feed", "my"):
            pg.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
            pg.wait_for_timeout(200)
        return ctx, pg, errors

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ============================================================ A. 전 화면 #of-dock 규격 통일
            ref_svg = None
            ref_style: dict = {}
            dock_routes_ok = 0
            for route, lang, expect_cur in DOCK_PAGES:
                ctx, pg, errors = new_page(browser, route, theme="light", w=390, h=844, favs=FAVS_SIX,
                                           is_home=route in ("ko/", "en/", "zh-hant/"))
                d = pg.evaluate(DOCK_JS)
                tag = f"[A] {route}"
                ok(not errors, f"{tag} 콘솔/리소스 오류: {errors[:3]}")
                ok(not d.get("missing"), f"{tag} 하단 이동 바(#of-dock) 없음")
                if d.get("missing"):
                    ctx.close(); continue
                ok(d["display"] == "grid", f"{tag} 390 하단 바 표시 오류: {d['display']}")
                ok(d["docOverflow"] <= 0, f"{tag} 가로 넘침 {d['docOverflow']}px")
                ok(d["overflow"] <= 0, f"{tag} 하단 바 내부 가로 넘침 {d['overflow']}px")
                ok(d["aria"] == DOCK_ARIA[lang], f"{tag} 하단 바 aria-label 오류: {d['aria']!r}")
                links = d["links"]
                ok(len(links) == 5, f"{tag} 하단 바 항목 수 {len(links)}")
                ok([l["label"] for l in links] == DOCK_LABELS[lang],
                   f"{tag} 하단 바 라벨/순서 오류: {[l['label'] for l in links]}")
                exp_hrefs = [LANG_HOME[lang], "/calendar/", "/feed/", "/my/", "/codes/"]
                ok([l["href"] for l in links] == exp_hrefs,
                   f"{tag} 하단 바 링크 오류: {[l['href'] for l in links]}")
                ok([l["data"] for l in links] == ["home", "calendar", "feed", "my", "codes"],
                   f"{tag} 하단 바 data-of-dock 순서 오류: {[l['data'] for l in links]}")
                ok(all(l["svgCount"] == 1 and l["svgW"] == 20 for l in links),
                   f"{tag} 하단 바 아이콘 누락/크기 오류: {[(l['svgCount'], l['svgW']) for l in links]}")
                svg_sig = "|".join(l["svgHtml"] for l in links)
                if ref_svg is None:
                    ref_svg = svg_sig
                ok(svg_sig == ref_svg, f"{tag} 하단 바 아이콘 모양이 기준 화면과 다름")
                ok(all(abs(l["h"] - 52) <= 0.6 for l in links),
                   f"{tag} 하단 바 링크 높이 52px 아님: {[l['h'] for l in links]}")
                ok(all(l["h"] >= 44 and l["w"] >= 44 for l in links),
                   f"{tag} 하단 바 터치 타깃 44px 미만: {[(l['w'], l['h']) for l in links]}")
                ok(max(l["w"] for l in links) - min(l["w"] for l in links) <= 0.6,
                   f"{tag} 하단 바 항목 폭 불균일: {[l['w'] for l in links]}")
                ok(abs(d["h"] - 53) <= 0.6, f"{tag} 하단 바 전체 높이 {d['h']} (52 + 1px 선 기대)")
                ok(abs(d["bottom"] - d["vh"]) <= 0.6,
                   f"{tag} 하단 바가 화면 맨 아래 고정 아님: bottom={d['bottom']} vh={d['vh']}")
                ok(all(l["fs"] >= 11.5 for l in links), f"{tag} 하단 바 글자 11.5px 미만")
                # 활성 상태 — aria-current + .is-active 둘 다
                active = [l for l in links if l["cur"] or "is-active" in l["cls"]]
                ok(all(l["cur"] and "is-active" in l["cls"] for l in active),
                   f"{tag} 활성 항목에 aria-current/.is-active 불일치: {[(l['href'], l['cur'], l['cls']) for l in active]}")
                ok(len(active) <= 1, f"{tag} 하단 바 활성 항목이 2개 이상: {[l['href'] for l in active]}")
                cur_hrefs = [l["href"] for l in active]
                ok(cur_hrefs == ([expect_cur] if expect_cur else []),
                   f"{tag} 하단 바 활성 항목 오류: {cur_hrefs} (기대 {expect_cur})")
                if active:
                    # 활성 탭은 화면 고유 강조색(--gold 토큰)은 따르되, 구조 규격(굵기·높이·상단 2px 표시·그림자)은 전 화면 같습니다.
                    a = active[0]
                    sig = {"fs": a["fs"], "h": a["h"], "w": a["w"], "svgW": a["svgW"],
                           "borderTopW": a["borderTopW"], "shadowOn": a["shadow"] != "none",
                           "fontWeight": a["fontWeight"]}
                    if "active" not in ref_style:
                        ref_style["active"] = sig
                    ok(sig == ref_style["active"], f"{tag} 활성 탭 구조 스타일이 기준과 다름: {sig} vs {ref_style['active']}")
                    ok(a["borderTopW"] == "2px" and a["shadow"] != "none",
                       f"{tag} 활성 탭 표시(상단 2px·그림자) 누락: {a['borderTopW']} / {a['shadow']}")
                dock_routes_ok += 1
                ctx.close()
            ok(dock_routes_ok == len(DOCK_PAGES),
               f"[A] 하단 바 규격 검사를 마친 화면 {dock_routes_ok}/{len(DOCK_PAGES)}")

            # A-2) 1280×800 에서는 하단 바 숨김 (전 화면)
            for route, lang, _ in (("ko/", "ko", 1), ("codes/", "ko", 1), ("wuwa/", "ko", 1),
                                   ("calendar/", "ko", 1), ("ko/ananta/", "ko", 1)):
                ctx, pg, errors = new_page(browser, route, theme="light", w=1280, h=800, favs=FAVS_SIX)
                d = pg.evaluate(DOCK_JS)
                ok(not errors, f"[A2] {route} 1280 오류: {errors[:2]}")
                ok(d.get("display") == "none", f"[A2] {route} 1280 에서 하단 바 노출: {d.get('display')}")
                ctx.close()

            # ============================================================ B. 전 화면 '오늘 핵심' 순서 통일
            EXPECT_ORDERS = (
                ["of-head", "of-today-line", "of-actions", "of-coupons", "of-patches"],       # 홈 · codes · 허브 (공통 마운트)
                ["of-head", "of-today-line", "of-controls", "of-coupons", "of-patches"],     # calendar · feed · MY
            )
            for route, lang, _ in DOCK_PAGES:
                for w, h in ((390, 844), (1280, 800)):
                    ctx, pg, errors = new_page(browser, route, theme="light", w=w, h=h, favs=FAVS_SIX,
                                               is_home=route in ("ko/", "en/", "zh-hant/"))
                    js = (TOP_JS.replace("__FIRST__", "null").replace("__HUBTITLE__", "null")
                          .replace("__HERO__", "null"))
                    t = pg.evaluate(js)
                    tag = f"[B] {route} {w}"
                    ok(not t.get("missing"), f"{tag} #of-top 없음")
                    if t.get("missing"):
                        ctx.close(); continue
                    ok(t["orderInTop"] == ["of-card of-mygames", "of-card of-today"],
                       f"{tag} 카드 순서 오류: {t['orderInTop']}")
                    ok(t["myBeforeToday"], f"{tag} 내 게임 바 → 오늘 핵심 문서 순서 오류")
                    ok(t["orderIds"] in EXPECT_ORDERS,
                       f"{tag} 오늘 핵심 내부 블록 순서 오류: {t['orderIds']}")
                    ok(t["title"] in ("오늘 핵심", "Today at a glance", "今日重點"),
                       f"{tag} 오늘 핵심 제목 오류: {t['title']!r}")
                    ok((t["lineText"] or "").strip() != "", f"{tag} 오늘 요약 빈 값")
                    # 시각적 순서: 헤더 → 요약 → 연결/필터 → 쿠폰 → 패치 (390 세로 / 1280 쿠폰 왼쪽·패치 오른쪽)
                    head, line = t["head"], t["line"]
                    ctrl = t["controls"] or t["actions"]
                    ok(head and line and ctrl and head["b"] <= line["t"] + 0.5 and line["b"] <= ctrl["t"] + 0.5,
                       f"[B] {route} {w} 요약/헤더 세로 순서 오류: head={head} line={line} ctrl={ctrl}")
                    if not t["couponsHidden"] and not t["patchesHidden"]:
                        cb, pb = t["coupons"], t["patches"]
                        if w == 390:
                            ok(ctrl["b"] <= cb["t"] + 0.5 and cb["b"] <= pb["t"] + 0.5,
                               f"{tag} 390 쿠폰 → 패치 세로 순서 오류: ctrl={ctrl} coupons={cb} patches={pb}")
                        else:
                            ok(abs(cb["t"] - pb["t"]) <= 2 and cb["l"] < pb["l"],
                               f"{tag} 1280 쿠폰(왼쪽) → 패치(오른쪽) 2열 오류: coupons={cb} patches={pb}")
                        ok(ctrl["b"] <= min(cb["t"], pb["t"]) + 0.5,
                           f"{tag} 연결 버튼이 쿠폰·패치 위에 있지 않음: ctrl={ctrl}")
                    ctx.close()

            # ============================================================ C. 390×844 · 1280×800 스크롤 0 가시성
            for w, h in ((390, 844), (1280, 800)):
                label = f"{w}x{h}"
                for route, kind, first_sel in AUDIT_PAGES:
                    favs_list = ("0", "6", "7", "12") if route in FULL_FAV_PAGES else ("0", "6")
                    for fav in favs_list:
                        is_home = kind == "home"
                        ctx, pg, errors = new_page(browser, route, theme="light", w=w, h=h, favs=FAVS[fav],
                                                   is_home=is_home)
                        js = (TOP_JS.replace("__FIRST__", first_sel)
                              .replace("__HUBTITLE__", HUB_TITLE_SEL)
                              .replace("__HERO__", first_sel))
                        t = pg.evaluate(js)
                        tag = f"[C] {route} {label} fav{fav}"
                        ok(not errors, f"{tag} 콘솔/리소스 오류: {errors[:3]}")
                        ok(not t.get("missing"), f"{tag} #of-top 없음")
                        if t.get("missing"):
                            ctx.close(); continue
                        ok(t["scrollY"] == 0, f"{tag} 초기 스크롤이 0이 아님: {t['scrollY']}")
                        ok(t["overflowX"] == 0, f"{tag} 가로 넘침 {t['overflowX']}px")
                        ok(t["theme"] == "light", f"{tag} 밝은 테마 기본 아님: {t['theme']!r}")
                        cover = t["dockTop"] if w == 390 else h
                        if w == 390:
                            ok(t["dockVis"] and t["dockTop"] is not None, f"{tag} 390 하단 바 고정 표시 안 됨")
                            ok(cover is not None and cover <= 791, f"{tag} 390 하단 바 상단 기준 초과: {cover}")
                        else:
                            ok(not t["dockVis"], f"{tag} 1280 하단 바 노출")
                            ok(cover == h, f"{tag} 1280 커버 기준 오류: {cover}")
                        # 공통: 내 게임 바 + 오늘 핵심 전체가 커버 위로
                        ok(inside(t["my"], cover, w), f"{tag} 내 게임 카드가 첫 화면 밖: {t['my']} cover={cover}")
                        ok(inside(t["today"], cover, w), f"{tag} 오늘 핵심 카드가 첫 화면 밖: {t['today']} cover={cover}")
                        ok(inside(t["line"], cover, w), f"{tag} 오늘 요약이 첫 화면 밖: {t['line']}")
                        ok(inside(t["actions"], cover, w), f"{tag} 오늘 핵심 연결 버튼이 첫 화면 밖: {t['actions']}")
                        ok(t["favCount"] == f"{fav} / 12", f"{tag} 내 게임 수 표기 오류: {t['favCount']!r}")
                        if fav == "0":
                            pick = pg.evaluate("() => { const b = document.querySelector('#of-fav-row .of-bigbtn'); if (!b) return null; const r = b.getBoundingClientRect(); return {h: r.height, t: r.top + scrollY, b: r.bottom + scrollY, l: r.left, r: r.right}; }")
                            ok(pick is not None and pick["h"] >= 44 and pick["t"] >= 0 and pick["b"] <= cover + 0.5,
                               f"{tag} 내 게임 고르기 버튼이 첫 화면 밖/44px 미만: {pick}")
                        else:
                            ok(t["favChips"] and all(inside(c, cover, w) and c["h"] >= 44 and c["hit"] for c in t["favChips"]),
                               f"{tag} 내 게임 칩이 첫 화면 밖/가림/44px 미만: {t['favChips'][-1] if t['favChips'] else None} cover={cover}")
                        # 마감 쿠폰 · 임박 패치 (068-E: 도구 화면 fav0 은 '내 게임만'이라 쿠폰 숨김)
                        tool_zero = kind == "tool" and fav == "0"
                        if tool_zero:
                            ok(t["couponsHidden"] is True, f"{tag} 068-E 스펙(도구 fav0)인데 쿠폰 카드 노출")
                        else:
                            ok(not t["couponsHidden"] and len(t["couponRows"]) == 1,
                               f"{tag} 오늘 마감 쿠폰 1건 누락: hidden={t['couponsHidden']} rows={len(t['couponRows'])}")
                            ok("SILVERPALACE1214" in t["couponText"], f"{tag} 쿠폰 코드 문구 누락: {t['couponText'][:60]!r}")
                            ok(inside(t["coupons"], cover, w) and t["couponRows"]
                               and all(inside(r, cover, w) and r["hit"] for r in t["couponRows"]),
                               f"{tag} 마감 쿠폰이 첫 화면 밖/가림: box={t['coupons']} rows={t['couponRows']}")
                        ok(not t["patchesHidden"] and len(t["patchRows"]) == 2,
                           f"{tag} 임박 패치 2건 누락: hidden={t['patchesHidden']} rows={len(t['patchRows'])}")
                        expect_patch = (("WuWa 4.0", "Star Rail 4.8") if route.startswith("en/")
                                        else ("鳴潮 4.0", "星穹鐵道 4.8") if route.startswith("zh-hant/")
                                        else ("명조 4.0", "스타레일 4.8"))
                        ok(all(pn in t["patchText"] for pn in expect_patch),
                           f"{tag} 임박 패치 문구 누락: {t['patchText'][:80]!r}")
                        ok(inside(t["patches"], cover, w) and t["patchRows"]
                           and all(inside(r, cover, w) and r["hit"] for r in t["patchRows"]),
                           f"{tag} 임박 패치가 첫 화면 밖/가림: box={t['patches']} rows={t['patchRows']}")
                        # 화면별 첫 핵심 블록
                        fb = t["firstBlock"]
                        ok(fb is not None, f"{tag} 첫 핵심 블록({first_sel}) 없음")
                        if fb:
                            ok(fb["t"] >= 0 and fb["t"] <= cover - 60,
                               f"{tag} 첫 핵심 블록 {first_sel} 이 첫 화면에 60px 이상 안 들어옴: top={fb['t']} cover={cover}")
                            ok(t["firstHit"], f"{tag} 첫 핵심 블록 {first_sel} 이 다른 요소에 가려짐/화면 밖")
                        # 허브: 제목 띠(h1)가 첫 화면 위쪽에 보이고 압축돼 있음
                        if kind in ("hub", "registry", "codes"):
                            hb = t["hubTitle"]
                            if hb:
                                ok(hb["t"] >= 0 and hb["b"] <= cover and (t["hubTitleText"] or "").strip() != "",
                                   f"{tag} 허브 제목(h1)이 첫 화면 밖/빈 값: {hb}")
                                max_h = 70 if w == 390 else 110
                                ok(hb["h"] <= max_h, f"{tag} 허브 제목 띠가 압축되지 않음: h={hb['h']} (≤{max_h})")
                        # 390: 대비·글자·터치 + 밝은 배경
                        if w == 390:
                            bad_c = pg.evaluate(CONTRAST_JS, ["#of-top", "#of-dock"])
                            ok(not bad_c, f"{tag} 대비 4.5:1 / 글자 11.5px 위반: {bad_c[:5]}")
                            bad_t = pg.evaluate(TOUCH_JS, ["#of-top", "#of-dock"])
                            ok(not bad_t, f"{tag} 44px 미만 터치 타깃: {bad_t[:5]}")
                            ok(t["bgAvg"] is not None and t["bgAvg"] >= 200,
                               f"{tag} 밝은 테마 배경이 밝지 않음: avg={t['bgAvg']}")
                        ctx.close()

            # ============================================================ D. 대표 화면 다크 테마에서도 같은 가시성
            for route, kind, first_sel in (("codes/", "codes", "#co-list li"), ("wuwa/", "hub", "#panel-roster .nx-card"),
                                           ("lol/", "hub", "#view-mayhem .card"), ("ko/ananta/", "registry", "#main .nx-grid--2, #main .nx-panel")):
                ctx, pg, errors = new_page(browser, route, theme="dark", w=390, h=844, favs=FAVS_SIX)
                js = (TOP_JS.replace("__FIRST__", first_sel)
                      .replace("__HUBTITLE__", HUB_TITLE_SEL)
                      .replace("__HERO__", first_sel))
                t = pg.evaluate(js)
                tag = f"[D] {route} dark"
                ok(not errors, f"{tag} 오류: {errors[:2]}")
                cover = t["dockTop"] if t["dockTop"] is not None else 844
                ok(t["scrollY"] == 0 and t["overflowX"] == 0, f"{tag} 스크롤/가로 넘침: {t['scrollY']}/{t['overflowX']}")
                ok(inside(t["today"], cover, 390), f"{tag} 오늘 핵심이 첫 화면 밖")
                ok(inside(t["patches"], cover, 390), f"{tag} 임박 패치가 첫 화면 밖")
                ok(t["firstBlock"] and t["firstBlock"]["t"] <= cover - 60,
                   f"{tag} 첫 핵심 블록이 첫 화면 밖: {t['firstBlock']}")
                bad_c = pg.evaluate(CONTRAST_JS, ["#of-top", "#of-dock"])
                ok(not bad_c, f"{tag} 다크 대비/글자 위반: {bad_c[:5]}")
                ok(t["bgAvg"] is not None and t["bgAvg"] <= 90, f"{tag} 다크 배경이 어둡지 않음: avg={t['bgAvg']}")
                ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    if problems:
        print("\n".join("FAIL " + x for x in problems[:80]))
        print(f"\n{checks} checks, {len(problems)} failed")
        return 1
    print(f"073-E global dock/today-order + mobile above-the-fold browser tests OK ({checks} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
