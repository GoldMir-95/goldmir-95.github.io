#!/usr/bin/env python3
"""068-E 한 화면 흐름 · 내 게임 필터 · 오늘 요약/쿠폰/패치 통합 브라우저 회귀 테스트.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/068e/test_oneflow_068e.py

dist/ 를 로컬 HTTP 서버로 열어 Playwright Chromium 으로 검증합니다.
  1) 세 페이지 공통 흐름 순서 · 390/1280 라이트/다크 · 44px 터치 · 11.5px 이상 · 대비 4.5:1 · 가로 넘침 0 · 탭바 가로 스크롤 0
  2) calendar: 전체/내 게임(보기 필터 저장) · 내 게임 칩 단일 전환 · 월간 달력 전환
  3) feed: 전체/내 게임(저장·복원) · 안 읽은 것만 · 모두 읽음 · 내 게임 칩 필터
  4) MY: 오늘의 숙제 첫 카드 · 전체/내 게임(저장·복원) · 게임 칩 집중 · 오늘 요약 복사
  5) 탭 간 실시간 동기화: 즐겨찾기(nexa:favs:v1)·사용 기록(nexa:codes:used) 변경이 다른 탭에 즉시 반영
  6) 즐겨찾기 0명: 쿠폰 숨김 · 내 게임 비활성 · 패치 전체 기준 표시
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
    {"slug": "starrail"}, {"slug": "lol"},
])
FAVS_SMALL = json.dumps([{"slug": "silver-palace"}, {"slug": "wuwa"}, {"slug": "starrail"}])
THEME_KEYS = {"calendar": "nexa:cal:theme", "feed": "nexa:feed:theme", "my": "nexa:my:theme"}
FAV_GAMES = {"silver-palace", "genshin", "wuwa", "starrail", "lol"}
KST = timezone(timedelta(hours=9))
# SILVERPALACE1214 만료(2026-12-22 00:59 KST) 이전 시각. 072-E/073-E와 같이 Playwright 시계를
# 고정해 실행 날짜와 관계없이 쿠폰 카드 시나리오가 같은 조건에서 검증되게 한다.
AT = datetime(2026, 12, 21, 20, 40, 0, tzinfo=KST)


def freeze_clock(pg) -> None:
    pg.clock.install(time=AT)
    pg.clock.pause_at(AT)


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

CONTRAST_JS = r"""() => {
  function parseRGB(s){ const m=s.match(/rgba?\(([^)]+)\)/); if(!m) return null; const p=m[1].split(',').map(x=>parseFloat(x)); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; }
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
      const fg=parseRGB(cs.color), bg=bgOf(el);
      const l1=lum(fg), l2=lum(bg); const ratio=(Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);
      const fs=parseFloat(cs.fontSize);
      if (ratio < 4.5 || fs < 11.5) out.push({t:(el.textContent||'').trim().slice(0,24), cls:String(el.className).slice(0,30), fs, ratio:+ratio.toFixed(2)});
    }
  }
  return out.slice(0, 10);
}"""

TOUCH_JS = r"""() => {
  const el = (id) => document.getElementById(id);
  const roots = [el('of-top'), el('of-dock')].filter(Boolean);
  const bad = [];
  for (const root of roots) {
    if (getComputedStyle(root).display === 'none') continue;
    for (const n of root.querySelectorAll('button, a')) {
      const r = n.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      const cs = getComputedStyle(n);
      if (cs.visibility === 'hidden' || cs.display === 'none') continue;
      if (n.disabled) continue;
      if (r.height < 44) bad.push({t: (n.innerText || '').trim().slice(0, 20), h: Math.round(r.height)});
    }
  }
  return bad.slice(0, 10);
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple[socketserver.TCPServer, str]:
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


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

    def new_page(browser, page: str, theme: str, w: int, h: int, favs: str | None = FAVS, extra: dict | None = None):
        ctx = browser.new_context(viewport={"width": w, "height": h})
        silver_pre_expiry_route(ctx)
        items = {"nexa:favs:v1": favs} if favs is not None else {}
        items[THEME_KEYS[page]] = theme
        if extra:
            items.update(extra)
        ctx.add_init_script(
            "(() => { const s=%s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(items))
        pg = ctx.new_page()
        freeze_clock(pg)
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("response", lambda r: errors.append(f"http {r.status} {r.url}")
              if r.status >= 400 and "giscus.app" not in r.url else None)
        pg.goto(f"{base}/{page}/", wait_until="networkidle")
        pg.wait_for_timeout(200)
        return ctx, pg, errors

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ============================================================ 1. 공통 흐름 · 레이아웃 · 접근성
            for theme in ("light", "dark"):
                for label, w, h in (("390x844", 390, 844), ("1280x800", 1280, 800)):
                    for page in ("calendar", "feed", "my"):
                        ctx, pg, errors = new_page(browser, page, theme, w, h)
                        ok(not errors, f"[1] {page} {theme} {label} 콘솔/리소스 오류: {errors[:3]}")
                        info = pg.evaluate("""(page) => {
                          const el = (id) => document.getElementById(id);
                          const top = el('of-top');
                          const panelId = {calendar:'panel-list', feed:'feed-panel', my:'panel-overview'}[page];
                          const panel = el(panelId);
                          const before = !!(top && panel && (top.compareDocumentPosition(panel) & Node.DOCUMENT_POSITION_FOLLOWING));
                          const cards = top ? Array.from(top.querySelectorAll(':scope > .of-card')).map(x => x.className) : [];
                          const coupons = el('of-coupons'), patches = el('of-patches');
                          const tabs = document.querySelector('.nx-tabs');
                          const dock = el('of-dock');
                          return {
                            theme: document.documentElement.dataset.theme,
                            top: !!top, before, cards,
                            today: (el('of-today-line') || el('my-today-line') || {}).innerText || '',
                            scope: el('of-scope') ? el('of-scope').innerText.replace(/\\n/g,' ') : '',
                            couponHidden: coupons ? coupons.hidden : true,
                            couponText: coupons ? coupons.innerText : '',
                            couponHref: coupons && coupons.querySelector('a.of-coupon') ? coupons.querySelector('a.of-coupon').getAttribute('href') : '',
                            patchHidden: patches ? patches.hidden : true,
                            patchText: patches ? patches.innerText : '',
                            patchHrefs: patches ? Array.from(patches.querySelectorAll('a.of-patch')).map(a => a.getAttribute('href')) : [],
                            favRow: el('of-fav-row') ? el('of-fav-row').innerText.replace(/\\n/g,' ') : '',
                            overflowX: document.documentElement.scrollWidth - window.innerWidth,
                            tabsScroll: tabs ? tabs.scrollWidth - tabs.clientWidth : 0,
                            dockDisplay: dock ? getComputedStyle(dock).display : 'none',
                            dockLinks: dock ? Array.from(dock.querySelectorAll('a')).map(a => a.getAttribute('href')) : []
                          };
                        }""", page)
                        tag = f"{page} {theme} {label}"
                        ok(info["theme"] == theme, f"[1] {tag} 테마 기본/저장 적용 오류: {info['theme']}")
                        ok(info["top"] and info["before"], f"[1] {tag} 한 화면 흐름이 본문 위에 있지 않음")
                        ok(info["cards"] == ["of-card of-mygames", "of-card of-today"], f"[1] {tag} 카드 순서 오류: {info['cards']}")
                        ok(info["today"].strip() != "", f"[1] {tag} 오늘 요약 빈 값")
                        ok("전체" in info["scope"] and "내 게임 5" in info["scope"], f"[1] {tag} 내 게임 필터 토글 오류: {info['scope']}")
                        ok(not info["couponHidden"] and "SILVERPALACE1214" in info["couponText"], f"[1] {tag} 오늘 마감 쿠폰 누락: {info['couponText'][:80]}")
                        ok("/codes/?game=silver&code=SILVERPALACE1214" in info["couponHref"], f"[1] {tag} 쿠폰 링크 오류: {info['couponHref']}")
                        ok(not info["patchHidden"] and "명조 4.0" in info["patchText"] and "스타레일 4.8" in info["patchText"],
                           f"[1] {tag} 임박 패치 카드 오류: {info['patchText'][:100]}")
                        ok("/wuwa/" in info["patchHrefs"] and "/starrail/" in info["patchHrefs"], f"[1] {tag} 패치 허브 링크 오류: {info['patchHrefs']}")
                        ok(info["overflowX"] <= 0, f"[1] {tag} 390 가로 넘침 {info['overflowX']}px")
                        ok(info["tabsScroll"] <= 1, f"[1] {tag} 탭바 가로 스크롤 {info['tabsScroll']}px")
                        if label == "390x844":
                            ok(info["dockDisplay"] == "grid", f"[1] {tag} 하단 한 손 바 숨김")
                            ok(set(info["dockLinks"]) >= {"/ko/", "/calendar/", "/feed/", "/my/", "/codes/"}, f"[1] {tag} 하단 바 링크 누락")
                        else:
                            ok(info["dockDisplay"] == "none", f"[1] {tag} 데스크톱 하단 바 노출")
                        if w == 390:
                            bad_touch = pg.evaluate(TOUCH_JS)
                            ok(not bad_touch, f"[1] {tag} 44px 미만 조작: {bad_touch}")
                            if theme == "light":
                                bad_contrast = pg.evaluate(CONTRAST_JS)
                                ok(not bad_contrast, f"[1] {tag} 대비/글자 크기 미달: {bad_contrast}")
                        ctx.close()

            # ============================================================ 1b. 즐겨찾기 0명
            for page in ("calendar", "feed", "my"):
                ctx, pg, errors = new_page(browser, page, "light", 390, 844, favs=None)
                info = pg.evaluate("""() => {
                  const el = (id) => document.getElementById(id);
                  const fav = el('of-scope') ? el('of-scope').querySelector('[data-of-scope="fav"]') : null;
                  return {
                    couponHidden: el('of-coupons') ? el('of-coupons').hidden : null,
                    patchHidden: el('of-patches') ? el('of-patches').hidden : null,
                    patchText: el('of-patches') ? el('of-patches').innerText : '',
                    scopeFavDisabled: fav ? fav.disabled : null,
                    favRowHtml: el('of-fav-row') ? el('of-fav-row').innerHTML : '',
                    today: (el('of-today-line') || el('my-today-line') || {}).innerText || ''
                  };
                }""")
                ok(not errors, f"[1b] {page} 오류: {errors[:2]}")
                ok(info["couponHidden"] is True, f"[1b] {page} 즐겨찾기 0명인데 쿠폰 카드가 보임")
                ok(info["scopeFavDisabled"] is True, f"[1b] {page} 즐겨찾기 0명인데 내 게임 버튼 활성")
                ok(info["patchHidden"] is False and "명조 4.0" in info["patchText"], f"[1b] {page} 전체 기준 임박 패치 누락")
                ok("of-bigbtn" in info["favRowHtml"] and "/my/" in info["favRowHtml"], f"[1b] {page} 내 게임 고르기 링크 누락")
                ok(info["today"].strip() != "", f"[1b] {page} 오늘 요약 빈 값")
                ctx.close()

            # ============================================================ 2. calendar 상호작용
            ctx, pg, errors = new_page(browser, "calendar", "light", 390, 844)
            pg.click('#of-scope [data-of-scope="fav"]')
            cal = pg.evaluate("""() => ({
              scopeFav: document.querySelector('#of-scope [data-of-scope="fav"]').getAttribute('aria-pressed'),
              view: localStorage.getItem('nexa:cal:view:v1'),
              text: document.getElementById('upcoming').innerText,
              viewState: window.__NEXACAL__.getViewState()
            })""")
            ok(cal["scopeFav"] == "true", f"[2] calendar 내 게임 범위 활성 실패: {cal['scopeFav']}")
            view = json.loads(cal["view"] or "{}")
            ok(set(view) == {"pokemon", "tft", "ananta"}, f"[2] calendar 내 게임 보기 필터 저장 오류: {view}")
            ok("명조" in cal["text"] and "스타레일" in cal["text"] and "포켓몬" not in cal["text"] and "TFT" not in cal["text"],
               f"[2] calendar 내 게임 일정 필터 오류: {cal['text'][:120]}")
            pg.reload(wait_until="networkidle")
            ok(pg.get_attribute('#of-scope [data-of-scope="fav"]', "aria-pressed") == "true", "[2] calendar 새로고침 후 내 게임 범위 복원 실패")
            pg.click('#of-fav-row [data-of-game="wuwa"]')
            cal1 = pg.evaluate("() => ({t: document.getElementById('upcoming').innerText, v: window.__NEXACAL__.getViewState()})")
            ok("명조" in cal1["t"] and "스타레일" not in cal1["t"], f"[2] calendar 내 게임 칩 단일 전환 오류: {cal1['t'][:100]}")
            pg.click('#of-fav-row [data-of-game="wuwa"]')
            cal2 = pg.evaluate("() => document.getElementById('upcoming').innerText")
            ok("스타레일" in cal2 and "원신" in cal2, f"[2] calendar 같은 칩 두 번 눌러 전체 복귀 실패: {cal2[:80]}")
            pg.click('#of-scope [data-of-scope="all"]')
            cal3 = pg.evaluate("() => ({v: localStorage.getItem('nexa:cal:view:v1'), t: document.getElementById('upcoming').innerText})")
            ok(json.loads(cal3["v"] or "{}") == {} and "포켓몬" in cal3["t"] and "롤토체스" in cal3["t"], f"[2] calendar 전체 보기 복귀 오류: {cal3['v']} / {cal3['t'][:120]}")
            pg.click('#of-actions button:has-text("월간 달력")')
            ok(pg.evaluate("() => document.getElementById('panel-month').hidden") is False, "[2] calendar 한 화면 흐름의 월간 달력 전환 실패")
            ok(not errors, f"[2] calendar 오류: {errors[:2]}")
            ctx.close()

            # ============================================================ 3. feed 상호작용
            ctx, pg, errors = new_page(browser, "feed", "light", 390, 844)
            st0 = pg.evaluate("() => ({n: document.querySelectorAll('#feed-groups article.fd').length, scope: window.__NEXAFEED__.getState().scope})")
            ok(st0["n"] >= 10 and st0["scope"] == "all", f"[3] feed 기본 상태 오류: {st0}")
            pg.click('#of-scope [data-of-scope="fav"]')
            feed_fav = pg.evaluate("""() => ({
              scope: window.__NEXAFEED__.getState().scope,
              saved: localStorage.getItem('nexa:feed:scope:v1'),
              games: Array.from(document.querySelectorAll('#feed-groups article.fd')).map(a => a.getAttribute('data-g')),
              pressed: document.querySelector('#of-scope [data-of-scope="fav"]').getAttribute('aria-pressed')
            })""")
            ok(feed_fav["scope"] == "fav" and feed_fav["saved"] == "fav" and feed_fav["pressed"] == "true",
               f"[3] feed 내 게임 범위 저장/상태 오류: {feed_fav}")
            ok(feed_fav["games"] and all(g in FAV_GAMES for g in feed_fav["games"]) and len(feed_fav["games"]) < st0["n"],
               f"[3] feed 내 게임 카드 필터 오류: {sorted(set(feed_fav['games']))}")
            pg.reload(wait_until="networkidle")
            ok(pg.evaluate("() => window.__NEXAFEED__.getState().scope") == "fav", "[3] feed 새로고침 후 내 게임 범위 복원 실패")
            pg.click('#of-scope [data-of-scope="all"]')
            ok(pg.evaluate("() => document.querySelectorAll('#feed-groups article.fd').length") == st0["n"], "[3] feed 전체 복귀 실패")
            # 안 읽은 것만 + 보이는 항목 모두 읽음 + 되돌리기
            pg.click("#unread-toggle")
            ok(pg.get_attribute("#unread-toggle", "aria-pressed") == "true", "[3] feed 안 읽은 것만 토글 실패")
            pg.click("#unread-toggle")
            pg.click("#feed-bulk-read")
            rd = pg.evaluate("() => ({read: Object.keys(JSON.parse(localStorage.getItem('nexa:feed:read:v1')||'{}')).length, unread: document.getElementById('unread-n').innerText, note: (document.getElementById('feed-read-note')||{}).innerText||''})")
            ok(rd["read"] >= st0["n"] and "0개" in rd["unread"] and "되돌리기" in rd["note"], f"[3] feed 모두 읽음/되돌리기 오류: {rd}")
            # 내 게임 칩으로 게임 필터 + 소식 없는 게임 안내
            pg.click('#of-fav-row [data-of-game="wuwa"]')
            ok(pg.evaluate("() => window.__NEXAFEED__.getState().game") == "wuwa", "[3] feed 내 게임 칩 게임 필터 실패")
            ok(pg.evaluate("() => document.querySelectorAll('#feed-groups article.fd').length") > 0, "[3] feed 명조 소식 카드 없음")
            pg.click('#of-fav-row [data-of-game="all"]')
            ok(pg.evaluate("() => window.__NEXAFEED__.getState().game") == "all", "[3] feed 내 게임 칩 전체 복귀 실패")
            ok(not errors, f"[3] feed 오류: {errors[:2]}")
            ctx.close()

            # ============================================================ 4. MY 상호작용
            ctx, pg, errors = new_page(browser, "my", "light", 390, 844)
            my0 = pg.evaluate("""() => ({
              titles: Array.from(document.querySelectorAll('#panel-overview > section.nx-card h2')).map(h => h.innerText),
              today: document.getElementById('my-today-line').innerText,
              coupons: document.getElementById('of-coupons').innerText,
              ovCodes: document.getElementById('ov-codes').innerText,
              ovEvents: document.getElementById('ov-events').innerText,
              copy: window.copyTodaySummary()
            })""")
            ok(my0["titles"][:6] == ["오늘의 숙제", "개인화 게임 비서", "내 게임", "최근 방문", "쿠폰 · 일정", "바로 이동"],
               f"[4] MY 개요 카드 위계 오류: {my0['titles'][:6]}")
            ok("숙제" in my0["today"] and "안 쓴 코드" in my0["today"], f"[4] MY 오늘 요약 오류: {my0['today']}")
            ok("SILVERPALACE1214" in my0["coupons"], "[4] MY 오늘 마감 쿠폰 누락")
            ok(my0["copy"].startswith("[NEXA 오늘 요약"), f"[4] MY 오늘 요약 복사 텍스트 오류: {my0['copy'][:40]}")
            pg.click('#of-scope [data-of-scope="fav"]')
            my1 = pg.evaluate("""() => ({
              scope: window.__NEXAMY__.getMyScope(), saved: localStorage.getItem('nexa:my:scope:v1'),
              ovCodes: document.getElementById('ov-codes').innerText,
              ovEvents: document.getElementById('ov-events').innerText,
              ovTasks: document.getElementById('ov-next').innerText
            })""")
            ok(my1["scope"] == "fav" and my1["saved"] == "fav", f"[4] MY 내 게임 범위 저장 오류: {my1['scope']}/{my1['saved']}")
            ok("포켓몬" not in my1["ovCodes"] and "포켓몬" not in my1["ovEvents"],
               f"[4] MY 내 게임 범위 코드/일정 필터 오류: {my1['ovCodes'][:60]} / {my1['ovEvents'][:60]}")
            ok(my1["ovTasks"].strip() != "" and all(x in my1["ovTasks"] for x in ("실버 팰리스",)) and "포켓몬" not in my1["ovTasks"],
               f"[4] MY 내 게임 범위 숙제 필터 오류: {my1['ovTasks'][:100]}")
            pg.reload(wait_until="networkidle")
            ok(pg.evaluate("() => window.__NEXAMY__.getMyScope()") == "fav", "[4] MY 새로고침 후 내 게임 범위 복원 실패")
            pg.click('#of-fav-row [data-of-game="wuwa"]')
            my2 = pg.evaluate("""() => ({
              focus: window.__NEXAMY__.myFocus(),
              ovCodes: document.getElementById('ov-codes').innerText,
              ovEvents: document.getElementById('ov-events').innerText,
              ovTasks: document.getElementById('ov-next').innerText
            })""")
            ok(my2["focus"] == "wuwa" and "WUTHERINGGIFT" in my2["ovCodes"] and "WUTHERINGGIFT" not in my2["ovEvents"] and "명조" in my2["ovEvents"],
               f"[4] MY 게임 칩 집중 필터 오류: {my2}")
            ok("명조" in my2["ovTasks"] or "명조" in my2["ovTasks"], f"[4] MY 명조 숙제 집중 오류: {my2['ovTasks'][:80]}")
            pg.click('#of-fav-row [data-of-game="wuwa"]')
            ok(pg.evaluate("() => window.__NEXAMY__.myFocus()") == "all", "[4] MY 같은 칩 두 번 눌러 전체 복귀 실패")
            pg.click('#of-scope [data-of-scope="all"]')
            my3 = pg.evaluate("() => ({scope: window.__NEXAMY__.getMyScope(), ovCodes: document.getElementById('ov-codes').innerText, events: document.getElementById('events-list').innerText})")
            ok(my3["scope"] == "all" and "포켓몬" in my3["ovCodes"] and "포켓몬" in my3["events"], f"[4] MY 전체 복귀 오류: {my3['scope']} / {my3['events'][:80]}")
            pg.click('#of-actions button:has-text("오늘의 숙제")')
            ok(pg.evaluate("() => document.getElementById('panel-tasks').hidden") is False, "[4] MY 오늘의 숙제 버튼 전환 실패")
            ok(not errors, f"[4] MY 오류: {errors[:2]}")
            ctx.close()

            # ============================================================ 5. 탭 간 실시간 동기화
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            silver_pre_expiry_route(ctx)
            ctx.add_init_script("(() => { localStorage.setItem('nexa:favs:v1', %s); localStorage.setItem('nexa:codes:used','{}'); localStorage.setItem('nexa:cal:theme','light'); localStorage.setItem('nexa:feed:theme','light'); localStorage.setItem('nexa:my:theme','light'); })()" % json.dumps(FAVS_SMALL))
            pa = ctx.new_page(); freeze_clock(pa); pa.goto(f"{base}/calendar/", wait_until="networkidle")
            pb = ctx.new_page(); freeze_clock(pb); pb.goto(f"{base}/feed/", wait_until="networkidle")
            pc = ctx.new_page(); freeze_clock(pc); pc.goto(f"{base}/my/", wait_until="networkidle")
            pd = ctx.new_page(); freeze_clock(pd); pd.goto(f"{base}/codes/", wait_until="networkidle")
            ok(all("SILVERPALACE1214" in pg.inner_text("#of-coupons") for pg in (pa, pb, pc)), "[5] 초기 세 탭 오늘 마감 쿠폰 표시 실패")
            # 다른 탭(codes)에서 사용 완료 체크 → A/B/C 탭 쿠폰 카드가 저장 변경에 즉시 반응해 숨김
            pd.evaluate("() => localStorage.setItem('nexa:codes:used', JSON.stringify({'silver:SILVERPALACE1214': true}))")
            pa.wait_for_timeout(400)
            hidden = [pg.evaluate("() => document.getElementById('of-coupons').hidden") for pg in (pa, pb, pc)]
            ok(all(hidden), f"[5] 사용 기록 변경 후 쿠폰 카드 숨김 실패(탭 A/B/C): {hidden}")
            # 다시 되돌리고, 다른 탭에서 즐겨찾기에서 실버를 빼면 A/B/C 내 게임 바·쿠폰·패치가 즉시 갱신
            pd.evaluate("() => localStorage.setItem('nexa:codes:used', '{}')")
            pa.wait_for_timeout(300)
            ok(all(not pg.evaluate("() => document.getElementById('of-coupons').hidden") for pg in (pa, pb, pc)), "[5] 사용 기록 되돌림 반영 실패")
            pd.evaluate("() => localStorage.setItem('nexa:favs:v1', JSON.stringify([{slug:'wuwa'},{slug:'starrail'}]))")
            pa.wait_for_timeout(400)
            for name, pg in (("calendar", pa), ("feed", pb), ("my", pc)):
                row = pg.inner_text("#of-fav-row")
                cout = pg.evaluate("() => document.getElementById('of-coupons').hidden")
                cnt = pg.inner_text("#of-fav-count")
                ok("실팰" not in row and "명조" in row and "스타레일" in row and cout is True and "2 / 12" in cnt,
                   f"[5] {name} 즐겨찾기 변경 실시간 반영 오류: row={row[:60]} hidden={cout} cnt={cnt}")
            # A 탭(캘린더) 내 게임 범위가 켜져 있었다면 즐겨찾기 변경 시 그 목록으로 다시 맞춰지는지
            pa.click('#of-scope [data-of-scope="fav"]')
            pa.wait_for_timeout(100)
            pd.evaluate("() => localStorage.setItem('nexa:favs:v1', JSON.stringify([{slug:'wuwa'},{slug:'starrail'},{slug:'genshin'}]))")
            pa.wait_for_timeout(400)
            view_after = json.loads(pa.evaluate("() => localStorage.getItem('nexa:cal:view:v1') || '{}'"))
            ok("genshin" not in view_after and "pokemon" in view_after, f"[5] calendar 내 게임 범위 중 즐겨찾기 추가 반영 오류: {view_after}")
            ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    if problems:
        print("\n".join("FAIL " + x for x in problems))
        print(f"\n{checks} checks, {len(problems)} failed")
        return 1
    print(f"068-E oneflow browser tests OK ({checks} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
