#!/usr/bin/env python3
"""072-E 홈·calendar·feed·MY 첫 화면 4요소 스크롤 0 — Playwright Chromium 회귀 테스트.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/072e/test_abovefold_072e.py

dist/ 를 로컬 HTTP 서버로 열어 KST 2026-12-21 20:40 (실버 팰리스 쿠폰 1 + 명조 4.0·스타레일 4.8 패치 2건)에
홈(ko/en/zh-hant) · calendar · feed · MY 4화면을 검증합니다.
  1) 홈(ko/en/zh-hant): 즐겨찾기 0/6/7/12개 × 라이트/다크 × 390×844 · 1280×800 —
     scrollY=0, 오늘 핵심 · 내 게임 · 마감 쿠폰 · 임박 패치 4요소가 #of-dock(390) 또는 뷰포트(1280) 위에
     완전히 보이고 빠른 이동(.hf-quick)도 첫 화면 안에 유지됩니다.
  2) 도구 화면(calendar · feed · MY): 즐겨찾기 6/7/12개에서 같은 4요소, 즐겨찾기 0개에서는 068-E 스펙
     (내 게임만 기준 → 쿠폰 숨김)을 지키며 내 게임 · 오늘 핵심 요약 · 임박 패치 3요소 + 본문 첫 카드가
     스크롤 0에서 #of-dock 위에 보입니다.
  3) 390×844 라이트/다크: 4요소가 그려진 영역(첫 화면)의 글자 대비 4.5:1 이상 · 글자 11.5px 이상 ·
     터치 타깃 44px 이상 · 가로 넘침 0. 라이트 테마는 밝은 배경(평균 RGB 200+).
  4) 모든 조건에서 콘솔 오류 0 · 리소스 오류 0.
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

# (경로, 이름, 홈 여부, 기대 쿠폰 문구, 기대 패치 문구 2개)
SCREENS = [
    ("ko/", "ko", True, "SILVERPALACE1214", ("명조 4.0", "스타레일 4.8")),
    ("en/", "en", True, "SILVERPALACE1214", ("WuWa 4.0", "Star Rail 4.8")),
    ("zh-hant/", "zh", True, "SILVERPALACE1214", ("鳴潮 4.0", "星穹鐵道 4.8")),
    ("calendar/", "calendar", False, "SILVERPALACE1214", ("명조 4.0", "스타레일 4.8")),
    ("feed/", "feed", False, "SILVERPALACE1214", ("명조 4.0", "스타레일 4.8")),
    ("my/", "my", False, "SILVERPALACE1214", ("명조 4.0", "스타레일 4.8")),
]

INFO_JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const qa = (s) => Array.from(document.querySelectorAll(s));
  const R = (el) => {
    if (!el) return null;
    const b = el.getBoundingClientRect();
    return { t: +(b.top + scrollY).toFixed(1), b: +(b.bottom + scrollY).toFixed(1),
             l: +b.left.toFixed(1), r: +b.right.toFixed(1), h: +b.height.toFixed(1), w: +b.width.toFixed(1) };
  };
  const hit = (el) => {
    if (!el) return false;
    const b = el.getBoundingClientRect();
    if (b.width < 1 || b.height < 1) return false;
    const x = Math.min(window.innerWidth - 1, Math.max(0, b.left + b.width / 2));
    const y = Math.min(window.innerHeight - 1, Math.max(0, b.top + Math.min(b.height / 2, 24)));
    const at = document.elementFromPoint(x, y);
    return !!(at && (at === el || el.contains(at) || at.contains(el)));
  };
  const dock = q('#of-dock');
  const dockVis = !!dock && getComputedStyle(dock).display !== 'none';
  const dockTop = dockVis ? +(dock.getBoundingClientRect().top + scrollY).toFixed(1) : null;
  const today = q('.of-today');
  const tcs = today ? getComputedStyle(today) : null;
  const bg = tcs ? (tcs.backgroundColor || '') : '';
  const m = bg.match(/rgba?\(([^)]+)\)/);
  let bgAvg = null;
  if (m) { const p = m[1].split(',').map(parseFloat); bgAvg = Math.round((p[0] + p[1] + p[2]) / 3); }
  const couponRows = qa('#of-coupons a.of-coupon');
  const patchRows = qa('#of-patches a.of-patch');
  const tiles = qa('.hf-quick .hero-sc');
  const favChips = qa('#of-fav-row .of-gbtn');
  return {
    scrollY: Math.round(scrollY), vw: window.innerWidth, vh: window.innerHeight,
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    theme: document.documentElement.getAttribute('data-theme'),
    dockVis, dockTop, bgAvg,
    top: R(q('#of-top')), my: R(q('#of-top .of-mygames')), today: R(today),
    line: R(q('#of-today-line')), actions: R(q('#of-actions')),
    couponsBox: R(q('#of-coupons')), patchesBox: R(q('#of-patches')),
    couponsHidden: q('#of-coupons') ? q('#of-coupons').hidden : true,
    patchesHidden: q('#of-patches') ? q('#of-patches').hidden : true,
    couponText: q('#of-coupons') ? q('#of-coupons').innerText : '',
    patchText: q('#of-patches') ? q('#of-patches').innerText : '',
    couponRows: couponRows.map((a) => ({ ...R(a), hit: hit(a) })),
    patchRows: patchRows.map((a) => ({ ...R(a), hit: hit(a) })),
    favChips: favChips.map((a) => R(a)),
    favPick: R(q('#of-fav-row .of-bigbtn')),
    myHit: hit(q('#of-top .of-mygames .of-gbtn') || q('#of-top .of-mygames .of-bigbtn')),
    lineHit: hit(q('#of-today-line')),
    hero: R(q('.hero--hub')), search: R(q('.hero--hub .quick-search-field')),
    quick: R(q('.hf-quick')), tiles: tiles.map((a) => ({ ...R(a), hit: hit(a) })),
    chips: R(q('.hf-chips')),
    panel: R(q('#panel-list, #feed-panel, #panel-overview')),
    card: R(q('#panel-list .nx-card, #feed-panel .nx-card, #panel-overview .nx-card')),
    firstContent: R(q('#upcoming .ev') || q('#feed-groups article.fd') || q('#ov-next .nx-check, #ov-next li')),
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
  return out.slice(0, 12);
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
      if (r.height < 44) bad.push({t:(n.innerText || n.getAttribute('aria-label') || '').trim().slice(0,20), h:Math.round(r.height)});
    }
  }
  return bad.slice(0, 12);
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple[socketserver.TCPServer, str]:
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def seed_js(theme: str, favs: str | None, is_home: bool) -> str:
    items: dict[str, str] = {"nexa:onboarded:v1": json.dumps({"v": 1}), "nexa:theme:v1": theme}
    if favs is not None:
        items["nexa:favs:v1"] = favs
    if is_home:
        items["nexa:recent-search:v1"] = RECENT
    for key in TOOL_THEME_KEY.values():
        items[key] = theme
    return "(() => { const s=%s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(items)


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

    def inside(r, cover, vw):
        return (r is not None and r["t"] >= -0.5 and r["b"] <= cover + 0.5
                and r["l"] >= -0.5 and r["r"] <= vw + 0.5)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ============================================================ 4화면 × 즐겨찾기 0/6/7/12 × 라이트/다크 × 390/1280
            for theme in ("light", "dark"):
                for label, w, h in (("390x844", 390, 844), ("1280x800", 1280, 800)):
                    for route, name, is_home, coupon_word, patch_words in SCREENS:
                        for fav in ("0", "6", "7", "12"):
                            # 068-E 스펙: 도구 화면은 '내 게임만' 기준이라 즐겨찾기 0개면 쿠폰 카드 숨김.
                            fav_tool_zero = (not is_home) and fav == "0"
                            ctx = browser.new_context(viewport={"width": w, "height": h},
                                                      timezone_id="Asia/Seoul", locale="ko-KR")
                            silver_pre_expiry_route(ctx)
                            ctx.add_init_script(seed_js(theme, FAVS[fav], is_home))
                            pg = ctx.new_page()
                            errors: list[str] = []
                            pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
                            pg.on("console", lambda m: errors.append("console:" + m.text)
                                  if m.type == "error" and "Failed to load resource" not in m.text else None)
                            pg.on("response", lambda r: errors.append(f"http {r.status} {r.url}")
                                  if r.status >= 400 and "giscus.app" not in r.url else None)
                            pg.clock.install(time=AT)
                            pg.clock.pause_at(AT)
                            pg.goto(f"{base}/{route}", wait_until="networkidle")
                            pg.wait_for_timeout(250)
                            if theme == "dark" and is_home:
                                pg.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
                                pg.wait_for_timeout(200)
                            inf = pg.evaluate(INFO_JS)
                            tag = f"{name} {theme} {label} fav{fav}"
                            cover = inf["dockTop"] if inf["dockTop"] is not None else h

                            ok(not errors, f"[1] {tag} 콘솔/리소스 오류: {errors[:3]}")
                            ok(inf["scrollY"] == 0, f"[1] {tag} 초기 스크롤이 0이 아님: {inf['scrollY']}")
                            ok(inf["overflowX"] == 0, f"[1] {tag} 가로 넘침 {inf['overflowX']}px")
                            ok(inf["theme"] == theme, f"[1] {tag} 테마 적용 오류: {inf['theme']!r}")
                            if w == 390:
                                ok(inf["dockVis"] and inf["dockTop"] is not None,
                                   f"[1] {tag} 390 하단 이동 바가 고정 표시되지 않음")
                                ok(cover <= 791, f"[1] {tag} 390 하단 바 상단 기준 초과: {cover}")
                            else:
                                ok(not inf["dockVis"], f"[1] {tag} 1280 하단 이동 바 노출")
                                ok(cover == h, f"[1] {tag} 1280 커버 기준 오류: {cover}")
                            if theme == "light":
                                ok(inf["bgAvg"] is not None and inf["bgAvg"] >= 200,
                                   f"[1] {tag} 밝은 테마 배경이 밝지 않음: avg={inf['bgAvg']}")
                            else:
                                ok(inf["bgAvg"] is not None and inf["bgAvg"] <= 90,
                                   f"[1] {tag} 다크 테마 배경이 어둡지 않음: avg={inf['bgAvg']}")

                            # ── 공통 4요소: 내 게임 · 오늘 핵심(요약·액션) ──
                            ok(inside(inf["my"], cover, w), f"[2] {tag} 내 게임 카드가 첫 화면 밖: {inf['my']}")
                            if fav == "0":
                                ok(inf["favPick"] is not None and inside(inf["favPick"], cover, w)
                                   and inf["favPick"]["h"] >= 44,
                                   f"[2] {tag} 내 게임 고르기 버튼이 첫 화면 밖: {inf['favPick']}")
                            else:
                                ok(inf["favChips"] and all(inside(c, cover, w) for c in inf["favChips"]),
                                   f"[2] {tag} 내 게임 칩이 첫 화면 밖: {inf['favChips'][-1] if inf['favChips'] else None}")
                            ok(inf["myHit"], f"[2] {tag} 내 게임 첫 조작이 다른 요소에 가려짐")
                            ok(inside(inf["today"], cover, w), f"[2] {tag} 오늘 핵심 카드가 첫 화면 밖: {inf['today']}")
                            ok(inside(inf["line"], cover, w) and inf["lineHit"],
                               f"[2] {tag} 오늘 핵심 요약이 첫 화면 밖/가림: {inf['line']}")
                            ok(inside(inf["actions"], cover, w),
                               f"[2] {tag} 오늘 핵심 연결 버튼이 첫 화면 밖: {inf['actions']}")

                            # ── 마감 쿠폰 · 임박 패치 ──
                            if fav_tool_zero:
                                ok(inf["couponsHidden"] is True,
                                   f"[2] {tag} 068-E 스펙(즐겨찾기 0명 도구 화면)인데 마감 쿠폰 카드가 보임")
                                ok(inf["patchesHidden"] is False and len(inf["patchRows"]) == 2,
                                   f"[2] {tag} 전체 기준 임박 패치 2건이 아님: rows={len(inf['patchRows'])}")
                            else:
                                ok(inf["couponsHidden"] is False and len(inf["couponRows"]) == 1,
                                   f"[2] {tag} 마감 쿠폰 1건이 보이지 않음: hidden={inf['couponsHidden']} rows={len(inf['couponRows'])}")
                                ok(inside(inf["couponsBox"], cover, w) and inf["couponRows"]
                                   and all(inside(r, cover, w) and r["hit"] for r in inf["couponRows"]),
                                   f"[2] {tag} 마감 쿠폰이 첫 화면 밖/가림: box={inf['couponsBox']} rows={inf['couponRows']}")
                                ok(coupon_word in inf["couponText"],
                                   f"[2] {tag} 마감 쿠폰 코드 누락: {inf['couponText'][:80]!r}")
                                ok(inf["patchesHidden"] is False and len(inf["patchRows"]) == 2,
                                   f"[2] {tag} 임박 패치 2건이 아님: rows={len(inf['patchRows'])}")
                            ok(inside(inf["patchesBox"], cover, w) and inf["patchRows"]
                               and all(inside(r, cover, w) and r["hit"] for r in inf["patchRows"]),
                               f"[2] {tag} 임박 패치가 첫 화면 밖/가림: box={inf['patchesBox']} rows={inf['patchRows']}")
                            ok(all(wd in inf["patchText"] for wd in patch_words),
                               f"[2] {tag} 임박 패치 문구 누락: {inf['patchText'][:100]!r}")

                            # ── 화면별 첫 화면 핵심 ──
                            if is_home:
                                ok(inside(inf["search"], cover, w),
                                   f"[2] {tag} 홈 검색창이 첫 화면 밖: {inf['search']}")
                                ok(inf["quick"] is not None and inside(inf["quick"], cover, w),
                                   f"[2] {tag} 홈 빠른 이동(.hf-quick)이 첫 화면 밖: {inf['quick']} cover={cover}")
                                ok(inf["tiles"] and len(inf["tiles"]) == 4
                                   and all(inside(t, cover, w) and t["h"] >= 44 and t["hit"] for t in inf["tiles"]),
                                   f"[2] {tag} 홈 빠른 이동 타일 오류: {inf['tiles']}")
                                ok(inf["chips"] is None or inside(inf["chips"], cover, w),
                                   f"[2] {tag} 홈 오늘 칩이 첫 화면 밖: {inf['chips']}")
                            else:
                                ok(inf["panel"] is not None and inf["panel"]["t"] >= 0
                                   and inf["panel"]["t"] <= cover,
                                   f"[2] {tag} 본문 패널이 첫 화면 밖: {inf['panel']} cover={cover}")
                                ok(inf["card"] is not None and inf["card"]["t"] >= 0
                                   and cover - inf["card"]["t"] >= 120,
                                   f"[2] {tag} 본문 첫 카드가 첫 화면에 충분히 안 들어옴: card={inf['card']} cover={cover}")

                            # ── 390: 첫 화면 영역 대비 4.5:1 · 글자 11.5px · 터치 44px ──
                            if w == 390:
                                roots = (["#of-top", "#of-dock", ".hero--hub", "#home-flow"] if is_home
                                         else ["#of-top", "#of-dock", "#panel-list .nx-card:first-of-type",
                                               "#feed-panel .nx-card:first-of-type", "#panel-overview .nx-card:first-of-type"])
                                bad_c = pg.evaluate(CONTRAST_JS, roots)
                                ok(not bad_c, f"[3] {tag} 대비 4.5:1 / 글자 11.5px 위반: {bad_c[:5]}")
                                bad_t = pg.evaluate(TOUCH_JS, ["#of-top", "#of-dock"] + (["#home-flow"] if is_home else []))
                                ok(not bad_t, f"[3] {tag} 44px 미만 터치 타깃: {bad_t[:5]}")
                            ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    if problems:
        print("\n".join("FAIL " + x for x in problems[:80]))
        print(f"\n{checks} checks, {len(problems)} failed")
        return 1
    print(f"072-E above-the-fold 4-element browser tests OK ({checks} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
