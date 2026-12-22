#!/usr/bin/env python3
"""070-E 전 화면 공통 하단 이동 바 · 내 게임 바 · 오늘 핵심 — Playwright Chromium 회귀 테스트.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \\
      python3 tests/070e/test_global_070e.py

dist/ 를 로컬 HTTP 서버로 열어 검증합니다.
  1) 홈(ko · en · zh-hant) · codes · 게임 허브(wuwa · lol) · registry 게임(ananta) —
     390×844 · 1280×800 × 라이트/다크: 같은 카드 순서(내 게임 → 오늘 핵심) · 오늘 요약 ·
     오늘 마감 쿠폰 · 임박 패치 · 44px 터치 · 11.5px 이상 · 4.5:1 대비 · 가로 넘침 0 · 콘솔 오류 0
  2) 하단 한 손 이동 바: 390 고정 · 1280 숨김 · 현재 화면 표시 · 언어 prefix(/ko/ · /en/ · /zh-hant/) ·
     본문 가림 방지용 하단 여백 · 정책 페이지는 하단 바만
  3) 내 게임 바: 게임 허브로 바로 가는 링크 칩 · 현재 허브 강조 · 즐겨찾기 0명 안내 · /my/ 이동
  4) 하단 바 왕복 내비게이션: 홈 → calendar → feed → MY → codes → 홈 · wuwa → codes
  5) 탭 간 실시간 동기화: nexa:favs:v1 · nexa:codes:used 변경이 홈 화면에 즉시 반영
  6) 정각 타이머 선갱신(가짜 시계): 쿠폰 만료 정각에 칩 소멸 · KST 자정에 날짜/문구 갱신
"""
from __future__ import annotations

import functools
import http.server
import json
import pathlib
import re
import socketserver
import sys
import threading
from datetime import datetime, timedelta, timezone

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
KST = timezone(timedelta(hours=9))
# SILVERPALACE1214 만료(2026-12-22 00:59 KST) 이전 시각. 072-E/073-E와 같이 Playwright 시계를
# 고정해 실행 날짜와 관계없이 쿠폰 시나리오를 검증한다.
AT = datetime(2026, 12, 21, 20, 40, 0, tzinfo=KST)

FAVS = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"},
])

# (경로, 기대 언어, 오늘 핵심 제목, 패치 이름, 하단 바 현재 링크, of-top 앞에 와야 할 첫 블록 셀렉터)
PAGES = [
    ("ko/", "ko", "오늘 핵심", "명조 4.0", "/ko/", ".hero--hub"),
    ("en/", "en", "Today at a glance", "WuWa 4.0", "/en/", ".hero--hub"),
    ("zh-hant/", "zh-Hant", "今日重點", "鳴潮 4.0", "/zh-hant/", ".hero--hub"),
    ("codes/", "ko", "오늘 핵심", "명조 4.0", "/codes/", ".nx-strip"),
    ("wuwa/", "ko", "오늘 핵심", "명조 4.0", None, ".wu-hero"),
    ("lol/", "ko", "오늘 핵심", "명조 4.0", None, ".strip"),
    ("ko/ananta/", "ko", "오늘 핵심", "명조 4.0", "/ko/", ".nx-strip"),
]

CONTRAST_JS = r"""() => {
  function parseRGB(s){ let m=s.match(/rgba?\(([^)]+)\)/); if(m){ const p=m[1].split(',').map(x=>parseFloat(x)); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; } m=s.match(/color\(srgb\s+([^)]+)\)/); if(m){ const p=m[1].split(/[\s\/]+/).map(x=>parseFloat(x)); return {r:p[0]*255,g:p[1]*255,b:p[2]*255,a:p.length>3?p[3]:1}; } return null; }
  function lum(c){ const f=(v)=>{v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); }
  function bgOf(el){ let e=el; while(e){ const c=parseRGB(getComputedStyle(e).backgroundColor); if(c && c.a>0.95) return c; e=e.parentElement; } return {r:255,g:255,b:255,a:1}; }
  const out=[]; const roots=[document.querySelector('#of-top'), document.querySelector('#of-dock')].filter(Boolean);
  for (const root of roots) {
    if (!root || getComputedStyle(root).display === 'none') continue;
    for (const el of root.querySelectorAll('*')) {
      const hasText = Array.from(el.childNodes).some(n=>n.nodeType===3 && n.textContent.trim());
      if (!hasText) continue;
      const r=el.getBoundingClientRect(); if(!r.width||!r.height) continue;
      const cs=getComputedStyle(el); if (cs.display==='none'||cs.visibility==='hidden') continue;
      if (el.closest('[hidden]')) continue;
      const fg=parseRGB(cs.color), bg=bgOf(el);
      if(!fg || !bg) continue;
      const l1=lum(fg), l2=lum(bg); const ratio=(Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);
      const fs=parseFloat(cs.fontSize);
      if (ratio < 4.5 || fs < 11.5) out.push({t:(el.textContent||'').trim().slice(0,24), cls:String(el.className).slice(0,30), fs, ratio:+ratio.toFixed(2)});
    }
  }
  return out.slice(0, 10);
}"""

TOUCH_JS = r"""() => {
  const roots=[document.querySelector('#of-top'), document.querySelector('#of-dock')].filter(Boolean);
  const bad=[];
  for (const root of roots) {
    if (getComputedStyle(root).display === 'none') continue;
    for (const n of root.querySelectorAll('button, a')) {
      const r=n.getBoundingClientRect(); if (!r.width || !r.height) continue;
      const cs=getComputedStyle(n); if (cs.visibility==='hidden'||cs.display==='none') continue;
      if (n.closest('[hidden]')) continue;
      if (n.disabled) continue;
      if (r.height < 44) bad.push({t:(n.innerText||'').trim().slice(0,20), h:Math.round(r.height)});
    }
  }
  return bad.slice(0, 10);
}"""

INFO_JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const top = q('#of-top'), dock = q('#of-dock');
  const cards = top ? Array.from(top.querySelectorAll(':scope > .of-card')).map(x => x.className) : [];
  const dockLinks = dock ? Array.from(dock.querySelectorAll('a')).map(a => ({
    href: a.getAttribute('href'), cur: a.getAttribute('aria-current') === 'page', text: (a.innerText || '').trim()
  })) : [];
  const chips = top ? Array.from(top.querySelectorAll('#of-fav-row [data-of-hub]')).map(a => ({
    hub: a.getAttribute('data-of-hub'), href: a.getAttribute('href'), cur: a.getAttribute('aria-current') === 'page', text: (a.innerText || '').trim()
  })) : [];
  return {
    top: !!top, cards,
    title: top ? (top.querySelector('#of-today-title') || {}).innerText || '' : '',
    line: top ? (top.querySelector('#of-today-line') || {}).innerText || '' : '',
    favCount: top ? (top.querySelector('#of-fav-count') || {}).innerText || '' : '',
    chips,
    couponsHidden: q('#of-coupons') ? q('#of-coupons').hidden : true,
    couponText: q('#of-coupons') ? q('#of-coupons').innerText : '',
    couponHref: q('#of-coupons a.of-coupon') ? q('#of-coupons a.of-coupon').getAttribute('href') : '',
    patchesHidden: q('#of-patches') ? q('#of-patches').hidden : true,
    patchText: q('#of-patches') ? q('#of-patches').innerText : '',
    patchHrefs: q('#of-patches') ? Array.from(q('#of-patches').querySelectorAll('a.of-patch')).map(a => a.getAttribute('href')) : [],
    actions: top ? Array.from(top.querySelectorAll('#of-actions a')).map(a => ({ href: a.getAttribute('href'), text: (a.innerText || '').trim() })) : [],
    dockDisplay: dock ? getComputedStyle(dock).display : 'none',
    dockLinks,
    dockLabel: dock ? (dock.getAttribute('aria-label') || '') : '',
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    padBottom: parseFloat(getComputedStyle(document.body).paddingBottom) || 0,
    topFollowsHero: (() => {
      if (!top) return false;
      const sels = __HERO__;
      for (const s of sels) {
        const h = q(s);
        if (h && h !== top && (h.compareDocumentPosition(top) & Node.DOCUMENT_POSITION_FOLLOWING)) return true;
      }
      return sels.length === 0;
    })(),
    game: (q('body') || {}).dataset ? document.body.getAttribute('data-game') : '',
  };
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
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

    def home_handler(route):
        resp = route.fetch()
        html = resp.text()
        m = re.search(r'(<script type="application/json" data-today-data>)(.*?)(</script>)', html, re.S)
        if m:
            try:
                data = json.loads(m.group(2))
                codes = data.get("codes")
                if isinstance(codes, list) and not any(
                        isinstance(row, list) and len(row) > 2 and row[2] == "SILVERPALACE1214" for row in codes):
                    codes.append(["silver", "silver-palace", "SILVERPALACE1214", "2026-12-22T00:59", "official"])
                    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
                    html = html[:m.start(2)] + payload + html[m.end(2):]
            except ValueError:
                pass
        route.fulfill(response=resp, body=html)

    ctx.route("**/assets/js/nexa-shared-data.js*", handler)
    ctx.route(re.compile(r".*/(ko|en|zh-hant)/$"), home_handler)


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

    def new_page(browser, route: str, theme: str, w: int, h: int, favs: str | None = FAVS,
                 wait: str = "domcontentloaded", freeze_at=None):
        ctx = browser.new_context(viewport={"width": w, "height": h})
        silver_pre_expiry_route(ctx)
        if favs is not None:
            ctx.add_init_script(
                "(() => { localStorage.setItem('nexa:favs:v1', %s); })()" % json.dumps(favs))
        pg = ctx.new_page()
        if freeze_at is not None:
            pg.clock.install(time=freeze_at)
            pg.clock.pause_at(freeze_at)
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append("console:" + m.text)
              if m.type == "error" and "Failed to load resource" not in m.text else None)
        pg.on("response", lambda r: errors.append(f"http {r.status} {r.url}")
              if r.status >= 400 and "giscus.app" not in r.url else None)
        pg.goto(f"{base}/{route}", wait_until=wait)
        pg.wait_for_timeout(350)
        if theme == "dark":
            pg.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
            pg.wait_for_timeout(450)
        return ctx, pg, errors

    def info(pg, hero_sels: list[str]) -> dict:
        js = INFO_JS.replace("__HERO__", json.dumps(hero_sels))
        return pg.evaluate(js)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ==================================================== 1. 전 화면 공통 흐름 · 레이아웃 · 접근성
            for theme in ("light", "dark"):
                for label, w, h in (("390x844", 390, 844), ("1280x800", 1280, 800)):
                    for route, lang, title, patch_name, dock_cur, hero in PAGES:
                        ctx, pg, errors = new_page(browser, route, theme, w, h, freeze_at=AT)
                        inf = info(pg, [hero])
                        tag = f"{route} {theme} {label}"
                        ok(not errors, f"[1] {tag} 콘솔/리소스 오류: {errors[:3]}")
                        ok(inf["top"], f"[1] {tag} 공통 마운트(#of-top) 없음")
                        ok(inf["cards"] == ["of-card of-mygames", "of-card of-today"],
                           f"[1] {tag} 카드 순서 오류: {inf['cards']}")
                        ok(inf["title"] == title, f"[1] {tag} 오늘 핵심 제목 언어 오류: {inf['title']!r}")
                        ok(inf["topFollowsHero"], f"[1] {tag} 공통 흐름이 상단 블록({hero}) 아래가 아님")
                        ok(inf["line"].strip() != "", f"[1] {tag} 오늘 요약 빈 값")
                        ok(not inf["couponsHidden"] and "SILVERPALACE1214" in inf["couponText"],
                           f"[1] {tag} 오늘 마감 쿠폰 누락: {inf['couponText'][:60]}")
                        ok("/codes/?game=silver&code=SILVERPALACE1214" in inf["couponHref"],
                           f"[1] {tag} 쿠폰 링크 오류: {inf['couponHref']}")
                        ok(not inf["patchesHidden"] and patch_name in inf["patchText"],
                           f"[1] {tag} 임박 패치 누락: {inf['patchText'][:80]}")
                        ok("/wuwa/" in inf["patchHrefs"], f"[1] {tag} 패치 허브 링크 오류: {inf['patchHrefs']}")
                        hub_ids = [c["hub"] for c in inf["chips"]]
                        ok(hub_ids[:1] == ["all"] and set(hub_ids) >= {"silver-palace", "genshin", "wuwa", "starrail", "lol", "ananta"},
                           f"[1] {tag} 내 게임 바 칩 누락: {hub_ids}")
                        ok(inf["favCount"] == "6 / 12", f"[1] {tag} 내 게임 수 오류: {inf['favCount']}")
                        act_hrefs = [a["href"] for a in inf["actions"]]
                        ok(act_hrefs == ["/calendar/", "/my/#tab-tasks", "/feed/"],
                           f"[1] {tag} 오늘 핵심 연결 버튼 오류: {act_hrefs}")
                        ok(inf["overflowX"] <= 0, f"[1] {tag} 가로 넘침 {inf['overflowX']}px")

                        # 하단 한 손 이동 바
                        hrefs = [l["href"] for l in inf["dockLinks"]]
                        home_href = {"en": "/en/", "zh-Hant": "/zh-hant/"}.get(lang, "/ko/")
                        ok(hrefs == [home_href, "/calendar/", "/feed/", "/my/", "/codes/"],
                           f"[1] {tag} 하단 바 링크/언어 prefix 오류: {hrefs}")
                        cur = [l["href"] for l in inf["dockLinks"] if l["cur"]]
                        ok(cur == ([dock_cur] if dock_cur else []), f"[1] {tag} 하단 바 현재 화면 표시 오류: {cur}")
                        if label == "390x844":
                            ok(inf["dockDisplay"] == "grid", f"[1] {tag} 하단 바 숨김")
                            ok(inf["padBottom"] >= 62, f"[1] {tag} 하단 바 여백 부족: {inf['padBottom']}px")
                            bad_touch = pg.evaluate(TOUCH_JS)
                            ok(not bad_touch, f"[1] {tag} 44px 미만 조작: {bad_touch}")
                        else:
                            ok(inf["dockDisplay"] == "none", f"[1] {tag} 데스크톱 하단 바 노출")
                        if w == 390:
                            bad_contrast = pg.evaluate(CONTRAST_JS)
                            ok(not bad_contrast, f"[1] {tag} 대비/글자 크기 미달: {bad_contrast}")
                        ctx.close()

            # ==================================================== 2. 내 게임 바 — 허브 링크 · 현재 허브 강조 · 언어 prefix
            for route, lang in (("ko/", "ko"), ("en/", "en"), ("zh-hant/", "zh-Hant")):
                ctx, pg, errors = new_page(browser, route, "light", 390, 844)
                inf = info(pg, [".hero--hub"])
                prefix = {"ko": "/ko/", "en": "/en/", "zh-Hant": "/zh-hant/"}[lang]
                by_hub = {c["hub"]: c for c in inf["chips"]}
                ok(by_hub.get("all", {}).get("href") == prefix + "#games", f"[2] {route} 전체 게임 링크 오류: {by_hub.get('all')}")
                ok(by_hub.get("ananta", {}).get("href") == prefix + "ananta/", f"[2] {route} registry 게임 언어 prefix 오류: {by_hub.get('ananta')}")
                ok(by_hub.get("wuwa", {}).get("href") == "/wuwa/", f"[2] {route} 허브 링크 오류: {by_hub.get('wuwa')}")
                ok(not any(c["cur"] for c in inf["chips"]), f"[2] {route} 홈에서 강조된 칩이 있음")
                ctx.close()

            for route, active in (("wuwa/", "wuwa"), ("lol/", "lol"), ("ko/ananta/", "ananta")):
                ctx, pg, errors = new_page(browser, route, "light", 390, 844)
                inf = info(pg, [".nx-strip"])
                cur = [c["hub"] for c in inf["chips"] if c["cur"]]
                ok(cur == [active], f"[2] {route} 현재 허브 칩 강조 오류: {cur}")
                by_hub = {c["hub"]: c for c in inf["chips"]}
                if active == "ananta":
                    ok(by_hub["ananta"]["href"] == "/ko/ananta/", f"[2] {route} ananta 링크 오류: {by_hub['ananta']}")
                ctx.close()

            # ==================================================== 3. 즐겨찾기 0명 — 쿠폰은 전체 기준 폴백(#115 빠른 칩과 같은 범위)
            for route in ("ko/", "codes/", "wuwa/"):
                ctx, pg, errors = new_page(browser, route, "light", 390, 844, favs=None, freeze_at=AT)
                inf = info(pg, [])
                ok(not errors, f"[3] {route} 오류: {errors[:2]}")
                ok(inf["favCount"] == "0 / 12", f"[3] {route} 내 게임 수 오류: {inf['favCount']}")
                ok(inf["couponsHidden"] is False and "SILVERPALACE1214" in inf["couponText"],
                   f"[3] {route} 즐겨찾기 0명인데 전체 기준 마감 쿠폰이 보이지 않음: {inf['couponText'][:80]}")
                ok("1개 전체 기준" in inf["couponText"] and "오늘 마감 쿠폰 1개 (전체 기준)" in inf["line"],
                   f"[3] {route} 즐겨찾기 0명 쿠폰 범위(전체 기준) 표시 누락: {inf['couponText'][:60]}")
                sub_href = pg.evaluate("() => { const a = document.querySelector('#of-coupons .of-sub-link'); return a ? a.getAttribute('href') : null; }")
                ok(sub_href is not None, f"[3] {route} 쿠폰 센터 링크(#of-coupons .of-sub-link) 없음: coupons={inf['couponText'][:60]!r}")
                ok(sub_href == "/codes/#today-all", f"[3] {route} 전체 기준 쿠폰 센터 링크 오류: {sub_href!r}")
                ok("/codes/?game=silver&code=SILVERPALACE1214" in inf["couponHref"],
                   f"[3] {route} 전체 기준 쿠폰 이동 대상 오류: {inf['couponHref']}")
                ok(inf["patchesHidden"] is False and "명조 4.0" in inf["patchText"],
                   f"[3] {route} 전체 기준 임박 패치 누락")
                bigbtn = pg.evaluate("""() => { const b = document.querySelector('#of-fav-row .of-bigbtn'); return b ? {href: b.getAttribute('href'), text: b.innerText.trim(), h: Math.round(b.getBoundingClientRect().height)} : null; }""")
                ok(bigbtn is not None and bigbtn["href"] == "/my/" and bigbtn["h"] >= 44,
                   f"[3] {route} 내 게임 고르기 버튼 오류: {bigbtn}")
                ctx.close()

            # ==================================================== 4. 하단 바 왕복 내비게이션
            ctx, pg, errors = new_page(browser, "ko/", "light", 390, 844)
            route_map = [("/calendar/", "calendar", "calendar"), ("/feed/", "feed", "feed"),
                         ("/my/", "my", "my"), ("/codes/", "codes", "codes"), ("/ko/", "hub", None)]
            for href, key, extra in route_map:
                pg.click(f'#of-dock a[href="{href}"]')
                pg.wait_for_url(f"**{href}", wait_until="domcontentloaded", timeout=15000)
                pg.wait_for_timeout(350)
                inf = info(pg, [])
                ok(inf["top"] and inf["cards"] == ["of-card of-mygames", "of-card of-today"],
                   f"[4] {href} 이동 후 공통 흐름 없음: {inf['cards']}")
                cur = [l["href"] for l in inf["dockLinks"] if l["cur"]]
                ok(cur == [href], f"[4] {href} 이동 후 하단 바 현재 표시 오류: {cur}")
                if extra:
                    ok(pg.evaluate("document.documentElement.getAttribute('data-nxs-game')") == extra,
                       f"[4] {href} 페이지 종류 오류")
            ok(not errors, f"[4] 왕복 내비게이션 오류: {errors[:2]}")
            ctx.close()

            # 게임 허브에서도 하단 바가 같은 목적지로 이어짐
            ctx, pg, errors = new_page(browser, "wuwa/", "light", 390, 844)
            pg.click('#of-dock a[href="/codes/"]')
            pg.wait_for_url("**/codes/", wait_until="domcontentloaded", timeout=15000)
            pg.wait_for_timeout(300)
            inf = info(pg, [])
            ok(inf["top"] and inf["dockDisplay"] == "grid", "[4] wuwa → codes 이동 후 공통 흐름/하단 바 없음")
            ok([l["href"] for l in inf["dockLinks"] if l["cur"]] == ["/codes/"], "[4] wuwa → codes 현재 표시 오류")
            ctx.close()

            # ==================================================== 5. 탭 간 실시간 동기화
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            silver_pre_expiry_route(ctx)
            ctx.add_init_script("localStorage.setItem('nexa:favs:v1', %s);" % json.dumps(json.dumps(
                [{"slug": "silver-palace"}, {"slug": "wuwa"}])))
            pa = ctx.new_page()
            pa.clock.install(time=AT); pa.clock.pause_at(AT)
            pa_errs: list[str] = []
            pa.on("pageerror", lambda e: pa_errs.append(str(e)))
            pa.goto(f"{base}/ko/", wait_until="domcontentloaded"); pa.wait_for_timeout(350)
            pb = ctx.new_page()
            pb.clock.install(time=AT); pb.clock.pause_at(AT)
            pb.goto(f"{base}/calendar/", wait_until="domcontentloaded"); pb.wait_for_timeout(350)
            ok(not pa_errs, f"[5] 홈 탭 오류: {pa_errs[:2]}")

            def snap(pg):
                return pg.evaluate("""() => ({
                  row: document.getElementById('of-fav-row').innerText.replace(/\\n/g, ' '),
                  count: document.getElementById('of-fav-count').innerText,
                  couponsHidden: document.getElementById('of-coupons').hidden,
                  couponText: document.getElementById('of-coupons').innerText,
                  line: document.getElementById('of-today-line').innerText,
                  patchText: document.getElementById('of-patches').innerText,
                })""")

            s0 = snap(pa)
            ok("실팰" in s0["row"] and "명조" in s0["row"] and s0["count"] == "2 / 12",
               f"[5] 초기 내 게임 바 오류: {s0}")
            ok(not s0["couponsHidden"] and "SILVERPALACE1214" in s0["couponText"], "[5] 초기 쿠폰 누락")
            ok("전체 기준" not in s0["couponText"] and "1개" in s0["couponText"],
               f"[5] 실버 포함 즐겨찾기에서 쿠폰이 내 게임 범위로 표시되지 않음: {s0['couponText'][:80]}")
            sub_fav = pa.evaluate("() => { const a = document.querySelector('#of-coupons .of-sub-link'); return a ? a.getAttribute('href') : null; }")
            ok(sub_fav is not None,
               f"[5] 쿠폰 센터 링크(#of-coupons .of-sub-link) 없음: coupons={s0['couponText'][:60]!r} hidden={s0['couponsHidden']}")
            ok(sub_fav == "/codes/#today-favs",
               f"[5] 실버 포함 즐겨찾기 쿠폰 센터 링크가 #today-favs 가 아님: {sub_fav!r}")

            # 다른 탭(calendar)에서 사용 완료 체크 → 홈 쿠폰 카드가 즉시 숨김 (내 게임 범위)
            pb.evaluate("""() => localStorage.setItem('nexa:codes:used', JSON.stringify({'silver:SILVERPALACE1214': true}))""")
            pa.wait_for_timeout(450)
            s1 = snap(pa)
            ok(s1["couponsHidden"] is True and "오늘 마감 쿠폰 0개" in s1["line"],
               f"[5] 사용 기록 변경 후 쿠폰 반영 실패: {s1}")

            # 되돌리면 다시 보임
            pb.evaluate("() => localStorage.setItem('nexa:codes:used', '{}')")
            pa.wait_for_timeout(450)
            ok(not snap(pa)["couponsHidden"], "[5] 사용 기록 되돌림 반영 실패")

            # 다른 탭에서 즐겨찾기 교체 → 홈 내 게임 바·쿠폰·패치가 즉시 갱신
            # (wuwa·starrail 만으로는 마감 쿠폰이 없으므로 전체 기준 폴백으로 1개 표시)
            pb.evaluate("""() => localStorage.setItem('nexa:favs:v1', JSON.stringify([{slug:'wuwa'},{slug:'starrail'}]))""")
            pa.wait_for_timeout(450)
            s2 = snap(pa)
            ok("실팰" not in s2["row"] and "명조" in s2["row"] and "스타레일" in s2["row"] and s2["count"] == "2 / 12",
               f"[5] 즐겨찾기 변경 실시간 반영 오류: row={s2['row'][:60]} count={s2['count']}")
            ok(s2["couponsHidden"] is False and "SILVERPALACE1214" in s2["couponText"] and "1개 전체 기준" in s2["couponText"],
               f"[5] 즐겨찾기에서 실버 제거 후 전체 기준 쿠폰 폴백 오류: {s2['couponText'][:80]}")
            ok("오늘 마감 쿠폰 1개 (전체 기준)" in s2["line"],
               f"[5] 즐겨찾기에서 실버 제거 후 오늘 요약 범위 표시 오류: {s2['line'][:80]}")
            sub_all = pa.evaluate("() => { const a = document.querySelector('#of-coupons .of-sub-link'); return a ? a.getAttribute('href') : null; }")
            ok(sub_all is not None,
               f"[5] 전체 기준 폴백 쿠폰 센터 링크(#of-coupons .of-sub-link) 없음: coupons={s2['couponText'][:60]!r}")
            ok(sub_all == "/codes/#today-all",
               f"[5] 전체 기준 폴백 쿠폰 센터 링크가 #today-all 이 아님: {sub_all!r}")
            # 전체 기준 폴백 상태에서 사용 완료 → 두 영역(요약·쿠폰 카드)에서 함께 빠짐
            pb.evaluate("""() => localStorage.setItem('nexa:codes:used', JSON.stringify({'silver:SILVERPALACE1214': true}))""")
            pa.wait_for_timeout(450)
            s3 = snap(pa)
            ok(s3["couponsHidden"] is True and "오늘 마감 쿠폰 0개" in s3["line"],
               f"[5] 전체 기준 폴백 사용 처리 후 두 영역 반영 실패: {s3}")
            pb.evaluate("() => localStorage.setItem('nexa:codes:used', '{}')")
            pa.wait_for_timeout(450)
            ok("명조 4.0" in s2["patchText"] and "스타레일 4.8" in s2["patchText"],
               f"[5] 즐겨찾기 변경 후 임박 패치 오류: {s2['patchText'][:80]}")
            ctx.close()

            # ==================================================== 6. 정각 타이머 선갱신 (가짜 시계)
            # 6a. 쿠폰 만료 정각(00:59)에 사용자 입력 없이 칩이 사라짐
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            silver_pre_expiry_route(ctx)
            ctx.add_init_script("localStorage.setItem('nexa:favs:v1', %s);" % json.dumps(json.dumps(
                [{"slug": "silver-palace"}, {"slug": "wuwa"}])))
            pg = ctx.new_page()
            pg.clock.install(time=datetime(2026, 12, 22, 0, 58, 30, tzinfo=KST))
            pg.goto(f"{base}/ko/", wait_until="domcontentloaded"); pg.wait_for_timeout(300)
            before = snap(pg)
            ok(not before["couponsHidden"] and "SILVERPALACE1214" in before["couponText"],
               f"[6a] 만료 30초 전 쿠폰이 보이지 않음: {before['couponText'][:60]}")
            pg.clock.fast_forward(35000)
            pg.wait_for_timeout(300)
            after = snap(pg)
            ok(after["couponsHidden"] is True and "오늘 마감 쿠폰 0개" in after["line"],
               f"[6a] 만료 정각 후 쿠폰/요약이 갱신되지 않음: {after}")
            ctx.close()

            # 6b. KST 자정에 날짜와 쿠폰 문구가 자동으로 다음 날로 갱신
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            silver_pre_expiry_route(ctx)
            ctx.add_init_script("localStorage.setItem('nexa:favs:v1', %s);" % json.dumps(json.dumps(
                [{"slug": "silver-palace"}, {"slug": "wuwa"}])))
            pg = ctx.new_page()
            pg.clock.install(time=datetime(2026, 12, 21, 23, 59, 40, tzinfo=KST))
            pg.goto(f"{base}/codes/", wait_until="domcontentloaded"); pg.wait_for_timeout(300)
            d0 = pg.evaluate("document.getElementById('of-today-date').innerText")
            ok("12월 21일" in d0, f"[6b] 자정 전 날짜 오류: {d0}")
            pg.clock.fast_forward(30000)
            pg.wait_for_timeout(300)
            d1 = pg.evaluate("""() => ({
              date: document.getElementById('of-today-date').innerText,
              when: (document.querySelector('#of-coupons .of-when') || {}).innerText || '',
              left: (document.querySelector('#of-coupons .of-left') || {}).innerText || ''
            })""")
            ok("12월 22일" in d1["date"], f"[6b] 자정 후 날짜 갱신 실패: {d1['date']}")
            ok(d1["when"].startswith("오늘 00:59 마감"), f"[6b] 자정 후 쿠폰 문구 갱신 실패: {d1['when']}")
            ok("남음" in d1["left"], f"[6b] 자정 후 남은 시간 갱신 실패: {d1['left']}")
            ctx.close()

            # 6c. 전체 기준 폴백(LoL만 즐겨찾기) 상태에서도 만료 정각에 요약·쿠폰이 함께 빠짐
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            silver_pre_expiry_route(ctx)
            ctx.add_init_script("localStorage.setItem('nexa:favs:v1', %s);" % json.dumps(json.dumps([{"slug": "lol"}])))
            pg = ctx.new_page()
            pg.clock.install(time=datetime(2026, 12, 22, 0, 58, 30, tzinfo=KST))
            pg.goto(f"{base}/ko/", wait_until="domcontentloaded"); pg.wait_for_timeout(300)
            before_fb = snap(pg)
            ok(not before_fb["couponsHidden"] and "SILVERPALACE1214" in before_fb["couponText"]
               and "1개 전체 기준" in before_fb["couponText"] and "오늘 마감 쿠폰 1개 (전체 기준)" in before_fb["line"],
               f"[6c] LoL만 즐겨찾기 30초 전 전체 기준 폴백 쿠폰/요약 오류: {before_fb}")
            merged_before = pg.evaluate("""() => { const c = document.querySelector('[data-hf-chip=\"coupon\"]'); return c ? {text: c.innerText.trim(), href: c.getAttribute('href')} : null; }""")
            if merged_before is not None:
                ok("1" in merged_before["text"] and merged_before["href"] == "/codes/#today-all",
                   f"[6c] #115 빠른 칩(home-flow)과 쿠폰 범위 불일치: {merged_before}")
            pg.clock.fast_forward(35000)
            pg.wait_for_timeout(300)
            after_fb = snap(pg)
            ok(after_fb["couponsHidden"] is True and "오늘 마감 쿠폰 0개" in after_fb["line"],
               f"[6c] 만료 정각 후 전체 기준 폴백 쿠폰/요약이 빠지지 않음: {after_fb}")
            merged_after = pg.evaluate("() => document.querySelector('[data-hf-chip=\"coupon\"]') ? true : false")
            if merged_before is not None:
                ok(merged_after is False, "[6c] 만료 정각 후 #115 빠른 칩(home-flow)이 남음")
            ctx.close()

            # ==================================================== 8. 홈 마감 쿠폰 범위 일치 (#115 빠른 칩과 같은 규칙)
            SCOPE_JS = r"""() => {
              const q = (s) => document.querySelector(s);
              const cp = q('#of-coupons'), sub = q('#of-coupons .of-sub-link'), row = q('#of-coupons a.of-coupon');
              const chip = q('[data-hf-chip="coupon"]');
              return {
                hidden: cp ? cp.hidden : true,
                count: cp ? ((cp.querySelector('.of-count') || {}).innerText || '') : '',
                subHref: sub ? sub.getAttribute('href') : '',
                rowHref: row ? row.getAttribute('href') : '',
                text: cp ? (cp.innerText || '').replace(/\\n/g, ' | ') : '',
                line: (q('#of-today-line') || {}).innerText || '',
                chip: chip ? { text: chip.innerText.trim(), href: chip.getAttribute('href') } : null,
              };
            }"""
            scope_cases = [
                (None, True, {"ko": "전체 기준", "en": "All games", "zh-Hant": "全部遊戲"},
                 {"ko": "1개 전체 기준", "en": "1 All games", "zh-Hant": "1個 全部遊戲"},
                 {"ko": "오늘 마감 쿠폰 1개 (전체 기준)", "en": "Codes ending today 1 (All games)", "zh-Hant": "今日到期兌換碼 1個（全部遊戲）"}),
                (json.dumps([{"slug": "lol"}]), True, {"ko": "전체 기준", "en": "All games", "zh-Hant": "全部遊戲"},
                 {"ko": "1개 전체 기준", "en": "1 All games", "zh-Hant": "1個 全部遊戲"},
                 {"ko": "오늘 마감 쿠폰 1개 (전체 기준)", "en": "Codes ending today 1 (All games)", "zh-Hant": "今日到期兌換碼 1個（全部遊戲）"}),
                (FAVS, False, {"ko": "전체 기준", "en": "All games", "zh-Hant": "全部遊戲"},
                 {"ko": "1개", "en": "1", "zh-Hant": "1個"},
                 {"ko": "오늘 마감 쿠폰 1개 ·", "en": "Codes ending today 1 ·", "zh-Hant": "今日到期兌換碼 1個 ·"}),
            ]
            for case_i, (seed, expect_all, scope_label, count_text, line_text) in enumerate(scope_cases):
                for route, lang in (("ko/", "ko"), ("en/", "en"), ("zh-hant/", "zh-Hant")):
                    ctx, pg, errors = new_page(browser, route, "light", 390, 844, favs=seed, freeze_at=AT)
                    sc = pg.evaluate(SCOPE_JS)
                    tag = f"[8] {route} 케이스{case_i}"
                    ok(not errors, f"{tag} 오류: {errors[:2]}")
                    ok(sc["hidden"] is False and "SILVERPALACE1214" in sc["text"], f"{tag} 마감 쿠폰 누락: {sc['text'][:80]}")
                    ok(sc["count"] == count_text[lang], f"{tag} 쿠폰 건수/범위 표시 오류: {sc['count']!r} (기대 {count_text[lang]!r})")
                    ok(sc["subHref"] == ("/codes/#today-all" if expect_all else "/codes/#today-favs"),
                       f"{tag} 쿠폰 센터 링크 오류: {sc['subHref']}")
                    ok("/codes/?game=silver&code=SILVERPALACE1214" in sc["rowHref"],
                       f"{tag} 쿠폰 행 이동 대상 오류: {sc['rowHref']}")
                    ok(line_text[lang] in sc["line"], f"{tag} 오늘 요약 범위 표시 오류: {sc['line']!r}")
                    if expect_all:
                        ok(scope_label[lang] in sc["count"], f"{tag} 전체 기준 범위 표시 누락: {sc['count']!r}")
                    else:
                        ok(scope_label[lang] not in sc["count"], f"{tag} 내 게임 범위인데 전체 기준 표시: {sc['count']!r}")
                    # PR #115(069-E home-flow)와 함께 적용된 통합 트리에서는 빠른 칩과 건수·이동 대상이 같아야 합니다.
                    if sc["chip"] is not None:
                        tag_chip = f"{tag} #115 빠른 칩"
                        ok(sc["chip"]["href"] == sc["subHref"],
                           f"{tag_chip} href 불일치: chip={sc['chip']['href']} today={sc['subHref']}")
                        num = "1" if lang != "zh-Hant" else "1"
                        ok(sc["chip"]["text"].endswith(num) and num in sc["chip"]["text"],
                           f"{tag_chip} 건수 불일치: {sc['chip']['text']!r}")
                    ctx.close()

            # 이동 대상 확인: 전체 기준 링크 → /codes/#today-all · 내 게임 링크 → /codes/#today-favs 에서 같은 쿠폰이 보입니다.
            for seed, expect_hash in ((json.dumps([{"slug": "lol"}]), "#today-all"), (FAVS, "#today-favs")):
                ctx, pg, errors = new_page(browser, "ko/", "light", 390, 844, favs=seed, freeze_at=AT)
                sub_link = pg.evaluate("() => { const a = document.querySelector('#of-coupons .of-sub-link'); return a ? a.getAttribute('href') : null; }")
                ok(sub_link is not None, f"[8] {expect_hash} 쿠폰 센터 링크(#of-coupons .of-sub-link) 없음")
                if sub_link is None:
                    ctx.close()
                    continue
                pg.click("#of-coupons .of-sub-link")
                pg.wait_for_url(f"**/codes/{expect_hash}", wait_until="domcontentloaded", timeout=15000)
                pg.wait_for_timeout(400)
                list_text = pg.evaluate("() => { const c = document.getElementById('co-list'); return c ? (c.innerText || '') : ''; }")
                ok("SILVERPALACE1214" in list_text, f"[8] {expect_hash} 쿠폰 센터 이동 후 쿠폰 누락: {list_text[:80]}")
                ok(pg.evaluate("() => location.hash") == expect_hash, f"[8] {expect_hash} 이동 후 해시 불일치")
                ok(not errors, f"[8] {expect_hash} 쿠폰 센터 오류: {errors[:2]}")
                ctx.close()

            # ==================================================== 9. 영문·번체 390px KR 배지/라벨 타일 넘침·잘림 0
            BADGE_FIT_JS = r"""() => {
              const out = [];
              const tileSel = '.hero-sc, .today-tile, .game-card, .pop-card, .today-my-link, .personal-card, .tool-card, .quick-tool-card';
              const near = (r, tr) => r.left < tr.left - 1 || r.right > tr.right + 1 || r.top < tr.top - 1 || r.bottom > tr.bottom + 1;
              for (const badge of document.querySelectorAll('.nx-lang-badge, .nx-kr-badge, .pop-kr-badge, .nx-tag--kr')) {
                const cs = getComputedStyle(badge);
                if (cs.display === 'none' || cs.visibility === 'hidden' || badge.closest('[hidden]')) continue;
                const r = badge.getBoundingClientRect(); if (!r.width || !r.height) continue;
                const tile = badge.closest(tileSel);
                if (!tile) continue;
                const tr = tile.getBoundingClientRect();
                if (near(r, tr)) out.push({badge: badge.textContent.trim(), tile: String(tile.className).slice(0, 44), d: [Math.round(r.left - tr.left), Math.round(r.right - tr.right), Math.round(r.top - tr.top), Math.round(r.bottom - tr.bottom)]});
                if (tile.scrollWidth - tile.clientWidth > 1) out.push({tileClip: String(tile.className).slice(0, 44), sw: tile.scrollWidth - tile.clientWidth});
              }
              for (const t of document.querySelectorAll('.hub-hero-shortcuts .hero-sc')) {
                if (getComputedStyle(t).display === 'none') continue;
                const tr = t.getBoundingClientRect();
                if (t.scrollWidth - t.clientWidth > 1) out.push({tileClip: String(t.className).slice(0, 44), sw: t.scrollWidth - t.clientWidth});
                for (const el of t.querySelectorAll('.hero-sc-title, .hero-sc-title *')) {
                  if (getComputedStyle(el).display === 'none') continue;
                  if (el.scrollWidth - el.clientWidth > 1) out.push({titleClip: String(el.className).slice(0, 30), sw: el.scrollWidth - el.clientWidth, text: (el.textContent || '').trim()});
                  const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
                  if (near(r, tr)) out.push({titleOut: String(el.className).slice(0, 30), text: (el.textContent || '').trim(), d: [Math.round(r.left - tr.left), Math.round(r.right - tr.right), Math.round(r.top - tr.top), Math.round(r.bottom - tr.bottom)]});
                }
              }
              return out.slice(0, 12);
            }"""
            for theme in ("light", "dark"):
                for route in ("en/", "zh-hant/"):
                    ctx, pg, errors = new_page(browser, route, theme, 390, 844)
                    bad_fit = pg.evaluate(BADGE_FIT_JS)
                    ok(not errors, f"[9] {route} {theme} 오류: {errors[:2]}")
                    ok(not bad_fit, f"[9] {route} {theme} 390px 타일 KR 배지/라벨 넘침·잘림: {bad_fit}")
                    ctx.close()

            # ==================================================== 7. 정책 페이지는 하단 이동 바만
            for label, w, h in (("390x844", 390, 844), ("1280x800", 1280, 800)):
                ctx, pg, errors = new_page(browser, "ko/about/", "light", w, h)
                inf = info(pg, [])
                ok(not errors, f"[7] about {label} 오류: {errors[:2]}")
                ok(inf["top"] is False, f"[7] about {label} 에 3종 세트가 붙음")
                ok(inf["dockDisplay"] == ("grid" if w == 390 else "none"), f"[7] about {label} 하단 바 표시 오류: {inf['dockDisplay']}")
                if w == 390:
                    ok([l["href"] for l in inf["dockLinks"]] == ["/ko/", "/calendar/", "/feed/", "/my/", "/codes/"],
                       f"[7] about 하단 바 링크 오류: {[l['href'] for l in inf['dockLinks']]}")
                ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    if problems:
        print("\n".join("FAIL " + x for x in problems))
        print(f"\n{checks} checks, {len(problems)} failed")
        return 1
    print(f"070-E global oneflow browser tests OK ({checks} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
