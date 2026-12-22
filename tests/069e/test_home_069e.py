#!/usr/bin/env python3
"""069-E 홈 개인화·검색·빠른 이동 한 손 조작 — Playwright Chromium 브라우저 회귀 테스트.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/069e/test_home_069e.py

dist/ 를 로컬 HTTP 서버로 열어 홈(/ko/, /en/, /zh-hant/)을 검증합니다.
  1) 390×844 · 1280×800 × 라이트/다크 × 즐겨찾기 있음/없음: 콘솔 오류 0 · 가로 넘침 0 · 첫 화면에
     검색+인기/최근 검색 · 내 게임 우선 랭킹 · 빠른 이동이 들어오는지 · 44px 터치 · 11.5px 글자 · 4.5:1 대비
  2) 랭킹 규칙: 즐겨찾기 → 최근 방문 → 인기 게임 순, 즐겨찾기 0명이면 인기 게임이 채움, '내 게임' 배지
  3) 전체 게임 목록(#games) 내 게임 우선 배치 + 배지
  4) 인기 검색 칩 클릭 바로 검색 · 최근 검색(홈 칩) 개별 삭제/초기화 · 검색 결과 내 게임 배지 · ?q= 진입
  5) 즐겨찾기 토글 즉시 반영 · storage/nexasync/pageshow 동기화 · 장르 탭 보존
  6) en·zh-hant 번역 라벨 · 넓은 화면 2열 배치 · 페이지 첫 로드 스크롤 0
  7) 가짜 시계(Playwright clock) 시간 경과 자동 갱신 — 페이지를 한 번만 열고 사용자 입력 없이
     마감(마지막 쿠폰 칩 소멸) · 24시간 진입(칩 반영) · KST 자정(타일→칩 순서, 새로 연 화면과 일치)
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
# 고정해 실행 날짜와 관계없이 1절 빠른 칩(쿠폰) 시나리오를 검증한다.
AT = datetime(2026, 12, 21, 20, 40, 0, tzinfo=KST)

FAVS = [
    {"slug": "lol", "name": "리그 오브 레전드", "url": "/lol/", "color": "#c8aa6e", "img": "/assets/img/games/lol.webp"},
    {"slug": "wuwa", "name": "명조", "url": "/wuwa/", "color": "#4fd3e0", "img": "/assets/img/games/wuwa.webp"},
]
VISITED = [
    {"slug": "starrail", "title": "붕괴: 스타레일", "url": "/starrail/", "t": 2000},
    {"slug": "genshin", "title": "원신", "url": "/genshin/", "t": 1000},
]
RECENT = ["명조 4.0", "원신"]

CONTRAST_JS = r"""(roots) => {
  function parseRGB(s){ let m=s.match(/rgba?\(([^)]+)\)/); if(m){ const p=m[1].split(',').map(x=>parseFloat(x)); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; } m=s.match(/color\(srgb\s+([^)]+)\)/); if(m){ const p=m[1].split(/[\s\/]+/).map(x=>parseFloat(x)); return {r:p[0]*255,g:p[1]*255,b:p[2]*255,a:p.length>3?p[3]:1}; } return null; }
  function lum(c){ const f=(v)=>{v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); }
  function bgOf(el){ let e=el; while(e){ const c=parseRGB(getComputedStyle(e).backgroundColor); if(c && c.a>0.95) return c; e=e.parentElement; } return {r:255,g:255,b:255,a:1}; }
  const out=[]; const sels = roots || ['.hero--hub', '#home-flow']; const list = sels.map(s => document.querySelector(s)).filter(Boolean);
  for (const root of list) {
    for (const el of root.querySelectorAll('*')) {
      const hasText = Array.from(el.childNodes).some(n=>n.nodeType===3 && n.textContent.trim());
      if (!hasText || el.closest('.cover-fallback')) continue;
      const r=el.getBoundingClientRect(); if(!r.width||!r.height) continue;
      const cs=getComputedStyle(el); if (cs.display==='none'||cs.visibility==='hidden') continue;
      const fg=parseRGB(cs.color), bg=bgOf(el);
      const l1=lum(fg), l2=lum(bg); const ratio=(Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);
      const fs=parseFloat(cs.fontSize);
      if (ratio < 4.5 || fs < 11.5) out.push({t:(el.textContent||'').trim().slice(0,24), cls:String(el.className).slice(0,36), fs, ratio:+ratio.toFixed(2)});
    }
  }
  return out.slice(0, 12);
}"""

TOUCH_JS = r"""() => {
  const bad=[];
  const roots=[document.querySelector('.hero--hub'), document.querySelector('#home-flow')].filter(Boolean);
  for (const root of roots) {
    for (const n of root.querySelectorAll('a, button')) {
      const r=n.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      const cs=getComputedStyle(n);
      if (cs.display==='none' || cs.visibility==='hidden') continue;
      if (n.closest('[hidden]')) continue;
      if (r.height < 44) bad.push({t:(n.innerText||n.getAttribute('aria-label')||'').trim().slice(0,24), h:Math.round(r.height)});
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


def seed_js(items: dict) -> str:
    return "(() => { const s=%s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(items)


def silver_pre_expiry_route(ctx) -> None:
    """074-E(#125)로 운영 데이터의 SILVERPALACE1214 가 EXPIRED 로 강등된 뒤에도,
    쿠폰 노출을 전제하는 이 브라우저 검사에서만 만료 전 테스트 데이터를 주입합니다.
    운영 데이터 파일과 만료 기준은 그대로 두고, 테스트 브라우저가 받는 응답만 바꿉니다."""
    def shared_handler(route):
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

    ctx.route("**/assets/js/nexa-shared-data.js*", shared_handler)
    ctx.route(re.compile(r".*/(ko|en|zh-hant)/$"), home_handler)


CLOCK_INIT_JS = r"""(() => {
  window.__evtLog = [];
  ['focus', 'pageshow', 'storage', 'nexa:favs', 'nexasync:change'].forEach((t) => {
    window.addEventListener(t, () => window.__evtLog.push(t));
  });
  document.addEventListener('visibilitychange', () => window.__evtLog.push('visibilitychange'));
  const origSet = window.setTimeout, origClear = window.clearTimeout;
  window.__timerLog = { scheduled: [], cleared: 0 };
  window.setTimeout = function (fn, delay) {
    const d = Number(delay) || 0;
    const st = new Error().stack || '';
    const entry = { delay: d, fired: false, cleared: false, id: 0, home: st.indexOf('nexa-homeflow.js') >= 0 };
    const id = origSet.call(window, function () { entry.fired = true; return fn.apply(this, arguments); }, delay);
    entry.id = id;
    window.__timerLog.scheduled.push(entry);
    return id;
  };
  window.clearTimeout = function (id) {
    window.__timerLog.cleared += 1;
    window.__timerLog.scheduled.forEach(function (e) { if (e.id === id) e.cleared = true; });
    return origClear.call(window, id);
  };
})();"""

CLOCK_STATE_JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const val = (k) => { const el = q('[data-today-value="' + k + '"]'); return el ? el.textContent.trim() : null; };
  const tileState = (k) => { const el = q('[data-today-value="' + k + '"]'); const t = el && el.closest ? el.closest('[data-today-tile]') : null; return t ? t.getAttribute('data-today-state') : null; };
  const box = q('[data-hf-chips]');
  return {
    chips: Array.from(document.querySelectorAll('.hf-chip')).map(a => ({key: a.getAttribute('data-hf-chip'), label: a.textContent.trim(), href: a.getAttribute('href')})),
    chipsHidden: !!(box && box.hidden),
    codes: val('codes'), events: val('events'), tasks: val('tasks'), news: val('news'),
    codesState: tileState('codes'), tasksState: tileState('tasks'),
    timerScheduled: (window.__timerLog ? window.__timerLog.scheduled.map(e => ({delay: e.delay, fired: e.fired, cleared: e.cleared, home: !!e.home})) : []),
    timerCleared: window.__timerLog ? window.__timerLog.cleared : 0,
    events: (window.__evtLog || []).slice(),
    now: Date.now()
  };
}"""


def clock_page(browser, base: str, *, at: datetime, payload: dict | None = None, store_items: dict | None = None):
    """가짜 시계를 설치한 홈(/ko/) — payload 를 주면 data-today-data JSON 만 바꿔서 내려줍니다."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, timezone_id="Asia/Seoul", locale="ko-KR")
    items: dict[str, str] = {"nexa:theme:v1": "light", "nexa:onboarded:v1": json.dumps({"v": 1})}
    if store_items:
        items.update(store_items)
    ctx.add_init_script(seed_js(items))
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        pat = re.compile(r'(<script type="application/json" data-today-data>).*?(</script>)', re.S)

        def handler(route):  # noqa: ANN001
            resp = route.fetch()
            html = pat.sub(lambda m: m.group(1) + body + m.group(2), resp.text(), count=1)
            route.fulfill(response=resp, body=html)

        ctx.route("**/ko/", handler)
    pg = ctx.new_page()
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
    pg.on("console", lambda m: errors.append("console:" + m.text)
          if m.type == "error" and "Failed to load resource" not in m.text else None)
    pg.on("response", lambda r: errors.append(f"http {r.status} {r.url}")
          if r.status >= 400 and "giscus.app" not in r.url else None)
    pg.clock.install(time=at)
    pg.clock.pause_at(at)
    pg.add_init_script(CLOCK_INIT_JS)
    pg.goto(f"{base}/ko/", wait_until="networkidle")
    pg.wait_for_timeout(200)
    return ctx, pg, errors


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

    def new_page(browser, path: str, *, w=390, h=844, theme="light", favs=None, visited=None,
                 recent=None, onboarded=True, extra=None, freeze_at=None):
        ctx = browser.new_context(viewport={"width": w, "height": h})
        silver_pre_expiry_route(ctx)
        items: dict[str, str] = {"nexa:theme:v1": theme}
        if favs is not None:
            items["nexa:favs:v1"] = json.dumps(favs, ensure_ascii=False)
        if visited is not None:
            items["nexa:visited:v1"] = json.dumps(visited, ensure_ascii=False)
        if recent is not None:
            items["nexa:recent-search:v1"] = json.dumps(recent, ensure_ascii=False)
        if onboarded:
            items["nexa:onboarded:v1"] = json.dumps({"v": 1})
        if extra:
            items.update(extra)
        ctx.add_init_script(seed_js(items))
        pg = ctx.new_page()
        if freeze_at is not None:
            pg.clock.install(time=freeze_at)
            pg.clock.pause_at(freeze_at)
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
        pg.on("console", lambda m: errors.append("console:" + m.text)
              if m.type == "error" and "Failed to load resource" not in m.text else None)
        pg.on("response", lambda r: errors.append(f"http {r.status} {r.url}")
              if r.status >= 400 and "giscus.app" not in r.url else None)
        pg.goto(f"{base}{path}", wait_until="networkidle")
        pg.wait_for_timeout(250)
        return ctx, pg, errors

    HOME_JS = r"""() => {
      const q = (s) => document.querySelector(s);
      const qa = (s) => Array.from(document.querySelectorAll(s));
      const rect = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {top: Math.round(b.top + scrollY), bottom: Math.round(b.bottom + scrollY), left: Math.round(b.left), right: Math.round(b.right), h: Math.round(b.height), w: Math.round(b.width)}; };
      const rows = qa('.hf-rank-row').map(r => ({slug: r.getAttribute('data-hf-slug'), kind: r.getAttribute('data-hf-kind'), badge: (r.querySelector('.hf-rank-badge')||{}).textContent||'', name: (r.querySelector('.hf-rank-name')||{}).textContent||'', h: rect(r).h}));
      return {
        theme: document.documentElement.getAttribute('data-theme'),
        scrollY: Math.round(scrollY),
        overflowX: document.documentElement.scrollWidth - window.innerWidth,
        hero: rect(q('.hero--hub')), flow: rect(q('#home-flow')), rank: rect(q('.hf-rank')), quick: rect(q('.hf-quick')),
        rankTitle: (q('#hf-rank-title')||{}).textContent || '',
        rankSub: (q('[data-hf-rank-sub]')||{}).textContent || '',
        rows,
        tiles: qa('.hf-quick .hero-sc').map(a => ({href: a.getAttribute('href'), title: (a.querySelector('.hero-sc-title')||{}).textContent||'', stat: (a.querySelector('.hero-sc-stat')||{}).textContent||'', h: rect(a).h})),
        chips: qa('.hf-chip').map(a => ({key: a.getAttribute('data-hf-chip'), label: a.textContent, href: a.getAttribute('href'), h: rect(a).h})),
        chipsHidden: !!q('[data-hf-chips]').hidden,
        hotChips: qa('.hub-hot-chip').map(b => ({term: b.getAttribute('data-hot-term'), h: rect(b).h})),
        recentHidden: !!q('[data-home-recent]').hidden,
        recentTerms: qa('[data-home-recent-chip]').map(b => b.getAttribute('data-home-recent-chip')),
        recentCount: qa('[data-home-recent-chip]').length,
        microOrder: (() => {
          const nodes = [q('.quick-search--inline'), q('.hub-hot'), q('[data-home-recent]'), q('#home-flow')];
          return nodes.every(Boolean) && nodes[0].compareDocumentPosition(nodes[1]) & 4 && nodes[1].compareDocumentPosition(nodes[2]) & 4 && nodes[2].compareDocumentPosition(nodes[3]) & 4;
        })(),
        rpgFirst: (q('#games [data-genre-group="rpg"] .game-grid .game-card')||{getAttribute:()=>null}).getAttribute('data-slug'),
        rpgFirstClass: (q('#games [data-genre-group="rpg"] .game-grid .game-card')||{}).className || '',
        mineBadges: qa('#games .hf-card-badge').map(b => ({slug: b.closest('.game-card').getAttribute('data-slug'), text: b.textContent, kind: b.getAttribute('data-hf-card-badge')})),
        vh: window.innerHeight
      };
    }"""

    def check_layout(pg, tag, *, expect_favs: bool, expect_recent: bool, w=390, h=844):
        info = pg.evaluate(HOME_JS)
        ok(info["overflowX"] == 0, f"[1] {tag} 가로 넘침 {info['overflowX']}px")
        ok(info["scrollY"] == 0, f"[1] {tag} 첫 로드 자동 스크롤 발생: scrollY={info['scrollY']}")
        ok(info["microOrder"], f"[1] {tag} 첫 화면 요소 순서(검색→인기검색→최근검색→홈흐름) 오류")
        ok(len(info["rows"]) == 5, f"[1] {tag} 랭킹 행 수 {len(info['rows'])} (기대 5)")
        ok(all(r["h"] >= 44 for r in info["rows"]), f"[1] {tag} 랭킹 행 터치 44px 미만: {[r for r in info['rows'] if r['h'] < 44]}")
        ok(len(info["tiles"]) == 4, f"[1] {tag} 빠른 이동 타일 {len(info['tiles'])}개 (기대 4)")
        ok(all(t["h"] >= 44 for t in info["tiles"]), f"[1] {tag} 빠른 이동 타일 44px 미만: {info['tiles']}")
        ok([t["href"] for t in info["tiles"]][:4] == ["/codes/", "/calendar/", "/feed/", "/my/"],
           f"[1] {tag} 빠른 이동 타일 링크 오류: {[t['href'] for t in info['tiles']]}")
        ok(all(c["h"] >= 44 for c in info["chips"]), f"[1] {tag} 빠른 칩 44px 미만: {info['chips']}")
        ok(len(info["hotChips"]) == 5 and all(c["h"] >= 44 for c in info["hotChips"]),
           f"[1] {tag} 인기 검색 칩 5개/44px 오류: {info['hotChips']}")
        ok(info["quick"]["bottom"] <= h, f"[1] {tag} 첫 화면({h}px) 안에 빠른 이동이 안 들어옴: bottom={info['quick']['bottom']}")
        if expect_recent:
            ok(not info["recentHidden"] and info["recentCount"] == 2 and info["recentTerms"] == RECENT,
               f"[1] {tag} 최근 검색 칩 표시 오류: hidden={info['recentHidden']} terms={info['recentTerms']}")
        else:
            ok(info["recentHidden"], f"[1] {tag} 최근 검색 없음인데 칩 영역이 보임")
        if expect_favs:
            ok([r["kind"] for r in info["rows"]][:4] == ["fav", "fav", "visited", "visited"],
               f"[1] {tag} 랭킹 종류 순서(fav→visited) 오류: {[r['kind'] for r in info['rows']]}")
            ok(all(r["badge"] == "★ 내 게임" for r in info["rows"][:2]), f"[1] {tag} 내 게임 배지 오류: {[r['badge'] for r in info['rows'][:2]]}")
            ok(info["rows"][0]["slug"] == "lol" and info["rows"][1]["slug"] == "wuwa", f"[1] {tag} 즐겨찾기 순서 오류: {[r['slug'] for r in info['rows'][:2]]}")
            ok(info["rankSub"] == "내 게임 우선", f"[1] {tag} 랭킹 부제 오류: {info['rankSub']!r}")
            ok(info["rpgFirst"] == "wuwa" and "is-mine" in info["rpgFirstClass"],
               f"[1] {tag} 게임 목록 내 게임 우선 배치 오류: first={info['rpgFirst']} cls={info['rpgFirstClass']}")
            ok(any(b["slug"] == "wuwa" and b["text"] == "내 게임" and b["kind"] == "fav" for b in info["mineBadges"]),
               f"[1] {tag} 내 게임 카드 배지 누락: {info['mineBadges']}")
            ok(any(b["slug"] == "starrail" and b["kind"] == "visited" for b in info["mineBadges"]),
               f"[1] {tag} 최근 방문 카드 배지 누락: {info['mineBadges']}")
        else:
            ok(all(r["kind"] == "popular" for r in info["rows"]), f"[1] {tag} 즐겨찾기 0명 랭킹 종류 오류: {[r['kind'] for r in info['rows']]}")
            ok([r["slug"] for r in info["rows"]] == ["silver-palace", "lol", "ananta", "genshin", "starrail"],
               f"[1] {tag} 즐겨찾기 0명 인기 게임 순서 오류: {[r['slug'] for r in info['rows']]}")
            ok(info["rankSub"] == "인기 게임", f"[1] {tag} 랭킹 부제 오류: {info['rankSub']!r}")
            ok(info["rpgFirst"] == "silver-palace" and "is-mine" not in info["rpgFirstClass"],
               f"[1] {tag} 즐겨찾기 0명인데 게임 목록이 바뀜: {info['rpgFirst']}")
            ok(not info["mineBadges"], f"[1] {tag} 즐겨찾기 0명인데 카드 배지가 붙음: {info['mineBadges']}")
        return info

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ============================================================ 1. 레이아웃·테마·접근성
            for theme in ("light", "dark"):
                for label, w, h in (("390x844", 390, 844), ("1280x800", 1280, 800)):
                    for mode in ("fav", "new"):
                        ctx, pg, errors = new_page(
                            browser, "/ko/", w=w, h=h, theme=theme,
                            favs=FAVS if mode == "fav" else [],
                            visited=VISITED if mode == "fav" else [],
                            recent=RECENT if mode == "fav" else [],
                            freeze_at=AT,
                        )
                        tag = f"ko {theme} {label} {mode}"
                        ok(not errors, f"[1] {tag} 콘솔/리소스 오류: {errors[:3]}")
                        info = check_layout(pg, tag, expect_favs=(mode == "fav"), expect_recent=(mode == "fav"), w=w, h=h)
                        ok((info["theme"] or "dark") == theme, f"[1] {tag} 테마 적용 오류: {info['theme']}")
                        if mode == "new":
                            labelset = [c["label"] for c in info["chips"]]
                            ok(any(l.startswith("오늘 마감 쿠폰") for l in labelset), f"[1] {tag} 빠른 칩에 오늘 마감 쿠폰 누락: {labelset}")
                            ok(any(l.startswith("오늘 일정") for l in labelset), f"[1] {tag} 빠른 칩에 오늘 일정 누락: {labelset}")
                            ok(all(c["href"].startswith("/codes/#today-all") for c in info["chips"] if c["key"] == "coupon"),
                               f"[1] {tag} 전체 기준 쿠폰 링크 오류: {info['chips']}")
                        else:
                            labelset = [c["label"] for c in info["chips"]]
                            ok(any(l.startswith("오늘 마감 쿠폰") for l in labelset), f"[1] {tag} 즐겨찾기 모드 빠른 칩에 쿠폰 누락(전체 폴백): {labelset}")
                            ok(any(l.startswith("오늘 일정") for l in labelset), f"[1] {tag} 즐겨찾기 모드 빠른 칩에 일정 누락(전체 폴백): {labelset}")
                            ok(info["tiles"][3]["stat"] == "내 게임 2개", f"[1] {tag} MY NEXA 타일 상태 오류: {info['tiles'][3]}")
                        if mode == "new":
                            ok(info["tiles"][3]["stat"] == "관심 게임 설정", f"[1] {tag} MY NEXA 신규 상태 오류: {info['tiles'][3]}")
                        bad_touch = pg.evaluate(TOUCH_JS)
                        ok(not bad_touch, f"[1] {tag} 44px 미만 조작: {bad_touch[:4]}")
                        bad_contrast = pg.evaluate(CONTRAST_JS)
                        ok(not bad_contrast, f"[1] {tag} 대비 4.5:1/11.5px 미만: {bad_contrast[:4]}")
                        if label == "1280x800":
                            ok(info["rank"]["left"] < info["quick"]["left"] and abs(info["rank"]["top"] - info["quick"]["top"]) <= 4,
                               f"[1] {tag} 넓은 화면 2열 배치 오류: rank={info['rank']} quick={info['quick']}")
                        ctx.close()

            # ============================================================ 2. 검색 UX — 인기 칩·최근 검색·결과 카드
            ctx, pg, errors = new_page(browser, "/ko/", theme="light", favs=FAVS, visited=VISITED, recent=RECENT)
            ok(not errors, f"[2] 검색 UX 콘솔 오류: {errors[:3]}")
            pg.click('[data-hot-term="명조 4.0"]')
            pg.wait_for_timeout(350)
            search = pg.evaluate(r"""() => {
              const input = document.querySelector('.quick-search--inline [data-search-input]');
              const panel = document.querySelector('.quick-search--inline [data-search-panel]');
              const items = Array.from(document.querySelectorAll('.quick-search--inline .quick-result'));
              return {
                value: input.value,
                panelHidden: panel.hidden,
                count: items.length,
                first: items.length ? {title: items[0].querySelector('.quick-result-title').textContent, href: items[0].getAttribute('href'),
                  mine: items[0].getAttribute('data-mine'), mineBadge: (items[0].querySelector('.quick-result-mine')||{}).textContent||'',
                  badge: (items[0].querySelector('.quick-result-badge')||{}).textContent||'', sub: (items[0].querySelector('.quick-result-sub')||{}).textContent||'',
                  thumb: !!items[0].querySelector('.quick-result-thumb'), h: Math.round(items[0].getBoundingClientRect().height)} : null,
                recent: JSON.parse(localStorage.getItem('nexa:recent-search:v1') || '[]'),
                homeRecent: Array.from(document.querySelectorAll('[data-home-recent-chip]')).map(b => b.getAttribute('data-home-recent-chip')),
                overflowX: document.documentElement.scrollWidth - window.innerWidth
              };
            }""")
            ok(search["value"] == "명조 4.0" and not search["panelHidden"], f"[2] 인기 칩 클릭이 검색을 실행하지 않음: {search}")
            ok(search["count"] > 0 and "명조" in search["first"]["title"], f"[2] '명조 4.0' 검색 결과 오류: {search['first']}")
            ok(search["first"]["mine"] == "1" and "내 게임" in search["first"]["mineBadge"],
               f"[2] 즐겨찾기 게임 결과에 '내 게임' 배지 누락: {search['first']}")
            ok(search["first"]["thumb"] and search["first"]["badge"] and search["first"]["h"] >= 44,
               f"[2] 검색 결과 카드 구성/44px 오류: {search['first']}")
            ok(search["recent"][0] == "명조 4.0", f"[2] 인기 칩 실행 검색어가 최근 검색에 저장되지 않음: {search['recent']}")
            ok(search["homeRecent"][0] == "명조 4.0" and len(search["homeRecent"]) == 2,
               f"[2] 홈 최근 검색 칩이 즉시 갱신되지 않음: {search['homeRecent']}")
            ok(search["overflowX"] == 0, f"[2] 검색 패널 열림 시 가로 넘침 {search['overflowX']}px")
            search_touch = pg.evaluate(r"""() => Array.from(document.querySelectorAll('.quick-search--inline .quick-chip, .quick-search--inline .quick-chip-remove, .quick-search--inline .quick-chips-clear, .quick-search--inline .quick-filter-chip')).filter(n => !n.closest('[hidden]') && n.getBoundingClientRect().height > 0).map(n => ({t: (n.innerText||'').trim().slice(0,16), h: Math.round(n.getBoundingClientRect().height)})).filter(x => x.h < 44)""")
            ok(not search_touch, f"[2] 검색 패널 칩 44px 미만: {search_touch[:4]}")
            # ESC 닫고 최근 검색 홈 칩으로 바로 검색
            pg.keyboard.press("Escape")
            pg.click('[data-home-recent-chip="원신"]')
            pg.wait_for_timeout(350)
            after_recent = pg.evaluate(r"""() => ({
              value: document.querySelector('.quick-search--inline [data-search-input]').value,
              panelHidden: document.querySelector('.quick-search--inline [data-search-panel]').hidden,
              count: document.querySelectorAll('.quick-search--inline .quick-result').length,
              first: (document.querySelector('.quick-search--inline .quick-result-title')||{}).textContent||''
            })""")
            ok(after_recent["value"] == "원신" and not after_recent["panelHidden"] and after_recent["count"] > 0,
               f"[2] 홈 최근 검색 칩 클릭 검색 실패: {after_recent}")
            pg.keyboard.press("Escape")
            # 최근 검색 개별 삭제
            pg.click('[data-home-recent-remove="원신"]')
            pg.wait_for_timeout(150)
            after_remove = pg.evaluate(r"""() => JSON.parse(localStorage.getItem('nexa:recent-search:v1') || '[]')""")
            ok(after_remove == ["명조 4.0"], f"[2] 최근 검색 개별 삭제 오류: {after_remove}")
            ok(pg.evaluate("Array.from(document.querySelectorAll('[data-home-recent-chip]')).map(b => b.getAttribute('data-home-recent-chip'))") == ["명조 4.0"],
               "[2] 개별 삭제 후 홈 최근 검색 칩이 갱신되지 않음")
            # 전체 지우기
            pg.click('[data-home-recent-clear]')
            pg.wait_for_timeout(150)
            ok(pg.evaluate("localStorage.getItem('nexa:recent-search:v1')") is None and pg.evaluate("document.querySelector('[data-home-recent]').hidden") is True,
               "[2] 최근 검색 전체 지우기/숨김 오류")
            ctx.close()

            # 검색 패널(결과·비어 있음) 명암 대비 · 글자 하한 — 라이트/다크
            for theme in ("light", "dark"):
                c2, pg2, e2 = new_page(browser, "/ko/", theme=theme, favs=FAVS, visited=VISITED, recent=RECENT)
                ok(not e2, f"[2] 검색 패널 {theme} 콘솔 오류: {e2[:3]}")
                pg2.click('[data-hot-term="명조 4.0"]')
                pg2.wait_for_timeout(350)
                bad = pg2.evaluate(CONTRAST_JS, ['.quick-search--inline [data-search-panel]'])
                ok(not bad, f"[2] 검색 결과 패널 {theme} 대비/글자 하한 위반: {bad[:4]}")
                pg2.keyboard.press("Escape")
                pg2.wait_for_timeout(80)
                pg2.click('.quick-search--inline [data-search-input]')
                pg2.wait_for_timeout(300)
                bad2 = pg2.evaluate(CONTRAST_JS, ['.quick-search--inline [data-search-panel]'])
                ok(not bad2, f"[2] 검색 빈 패널 {theme} 대비/글자 하한 위반: {bad2[:4]}")
                c2.close()

            # ============================================================ 3. ?q= 진입 · 장르 탭 · 즐겨찾기 토글 즉시 반영
            ctx, pg, errors = new_page(browser, "/ko/?q=%EC%9B%90%EC%8B%A0", theme="light", favs=FAVS, visited=VISITED, recent=[])
            ok(not errors, f"[3] ?q= 진입 콘솔 오류: {errors[:3]}")
            qinfo = pg.evaluate(r"""() => ({
              value: document.querySelector('.quick-search--inline [data-search-input]').value,
              panelHidden: document.querySelector('.quick-search--inline [data-search-panel]').hidden,
              count: document.querySelectorAll('.quick-search--inline .quick-result').length,
              first: (document.querySelector('.quick-search--inline .quick-result-title')||{}).textContent||''
            })""")
            ok(qinfo["value"] == "원신" and not qinfo["panelHidden"] and qinfo["count"] > 0 and "원신" in qinfo["first"],
               f"[3] ?q=원신 직접 진입 검색 실패: {qinfo}")
            pg.keyboard.press("Escape")
            # 장르 탭 보존
            pg.click('[data-genre-filter="rpg"]')
            pg.wait_for_timeout(150)
            genre = pg.evaluate(r"""() => {
              const cards = Array.from(document.querySelectorAll('#games [data-genre-card]')).filter(c => !c.hidden).map(c => c.getAttribute('data-genre'));
              const blocks = Array.from(document.querySelectorAll('#games [data-genre-group]')).filter(b => !b.hidden).map(b => b.getAttribute('data-genre-group'));
              return {genres: Array.from(new Set(cards)), blocks, selected: document.querySelector('[data-genre-filter="rpg"]').getAttribute('aria-selected')};
            }""")
            ok(genre["genres"] == ["rpg"] and genre["blocks"] == ["rpg"] and genre["selected"] == "true",
               f"[3] 장르 탭 필터 회귀: {genre}")
            pg.click('[data-genre-filter="all"]')
            pg.wait_for_timeout(120)
            # ★ 토글 → 랭킹·배지 즉시 반영 (ananta 추가)
            pg.evaluate("document.querySelector('#popular [data-fav-toggle=\"ananta\"]').click()")
            pg.wait_for_timeout(200)
            after_fav = pg.evaluate(r"""() => ({
              favs: JSON.parse(localStorage.getItem('nexa:favs:v1')||'[]').map(x => x.slug),
              rows: Array.from(document.querySelectorAll('.hf-rank-row')).map(r => ({slug: r.getAttribute('data-hf-slug'), kind: r.getAttribute('data-hf-kind'), badge: r.querySelector('.hf-rank-badge').textContent})),
              sub: document.querySelector('[data-hf-rank-sub]').textContent,
              cardBadge: (() => { const c = document.querySelector('#games .game-card[data-slug="ananta"]'); const b = c && c.querySelector('.hf-card-badge'); return b ? b.textContent : null; })()
            })""")
            ok("ananta" in after_fav["favs"], f"[3] ★ 토글 저장 실패: {after_fav['favs']}")
            ok(any(r["slug"] == "ananta" and r["kind"] == "fav" for r in after_fav["rows"]),
               f"[3] ★ 토글 후 랭킹에 내 게임으로 올라오지 않음: {after_fav['rows']}")
            ok(after_fav["sub"] == "내 게임 우선" and after_fav["cardBadge"] == "내 게임",
               f"[3] ★ 토글 후 부제/카드 배지 오류: {after_fav}")
            ctx.close()

            # ============================================================ 4. 실시간 동기화 — storage / nexa:favs / pageshow / 최근 검색
            ctx, pg, errors = new_page(browser, "/ko/", theme="light", favs=[], visited=[], recent=[])
            # 4a) 다른 탭에서 즐겨찾기 변경 → storage 이벤트
            sync1 = pg.evaluate(r"""() => {
              const favs = [{slug:'pokemon', name:'포켓몬 챔피언스', url:'/pokemon/', color:'#f5c542', img:'/assets/img/games/pokemon.webp'}];
              localStorage.setItem('nexa:favs:v1', JSON.stringify(favs));
              window.dispatchEvent(new StorageEvent('storage', { key: 'nexa:favs:v1', newValue: JSON.stringify(favs) }));
              return {rows: Array.from(document.querySelectorAll('.hf-rank-row')).map(r => ({slug: r.getAttribute('data-hf-slug'), kind: r.getAttribute('data-hf-kind')})),
                      sub: document.querySelector('[data-hf-rank-sub]').textContent};
            }""")
            ok(sync1["rows"][0]["slug"] == "pokemon" and sync1["rows"][0]["kind"] == "fav" and sync1["sub"] == "내 게임 우선",
               f"[4] storage 이벤트 후 랭킹 즉시 반영 실패: {sync1}")
            # 4b) 최근 검색 변경 → storage 이벤트 → 홈 최근 검색 칩 표시
            sync2 = pg.evaluate(r"""() => {
              localStorage.setItem('nexa:recent-search:v1', JSON.stringify(['LoL', '쿠폰']));
              window.dispatchEvent(new StorageEvent('storage', { key: 'nexa:recent-search:v1', newValue: JSON.stringify(['LoL', '쿠폰']) }));
              return {hidden: document.querySelector('[data-home-recent]').hidden,
                      terms: Array.from(document.querySelectorAll('[data-home-recent-chip]')).map(b => b.getAttribute('data-home-recent-chip'))};
            }""")
            ok(sync2["hidden"] is False and sync2["terms"] == ["LoL", "쿠폰"], f"[4] 최근 검색 storage 동기화 실패: {sync2}")
            # 4c) nexa:favs(같은 문서) → 최근 방문 변경 후 pageshow → 반영
            pg.evaluate("document.querySelector('#popular [data-fav-toggle=\"tft\"]').click()")
            pg.wait_for_timeout(120)
            sync3 = pg.evaluate(r"""() => {
              const visited = [{slug:'genshin', title:'원신', url:'/genshin/', t: Date.now()}];
              localStorage.setItem('nexa:visited:v1', JSON.stringify(visited));
              window.dispatchEvent(new Event('pageshow'));
              return Array.from(document.querySelectorAll('.hf-rank-row')).map(r => ({slug: r.getAttribute('data-hf-slug'), kind: r.getAttribute('data-hf-kind')}));
            }""")
            ok(sync3[0]["slug"] == "pokemon" and sync3[1]["slug"] == "tft" and sync3[2]["slug"] == "genshin" and sync3[2]["kind"] == "visited",
               f"[4] nexa:favs/pageshow 후 랭킹 동기화 실패: {sync3[:3]}")
            # 4d) nexasync:change 이벤트(다른 탭 즐겨찾기) → 반영
            sync4 = pg.evaluate(r"""() => {
              localStorage.setItem('nexa:favs:v1', JSON.stringify([{slug:'wuwa', name:'명조', url:'/wuwa/'}]));
              window.dispatchEvent(new CustomEvent('nexasync:change', { detail: { key: 'nexa:favs:v1' } }));
              return Array.from(document.querySelectorAll('.hf-rank-row')).map(r => ({slug: r.getAttribute('data-hf-slug'), kind: r.getAttribute('data-hf-kind')}))[0];
            }""")
            ok(sync4["slug"] == "wuwa" and sync4["kind"] == "fav", f"[4] nexasync:change 동기화 실패: {sync4}")
            ctx.close()

            # ============================================================ 4.5 MY 타일 → 관심 게임 설정(온보딩) → 랭킹 반영
            ctx, pg, errors = new_page(browser, "/ko/", theme="light", favs=[], visited=[], recent=[])
            ok(pg.evaluate("document.querySelector('[data-hero-shortcut=\"my\"]').getAttribute('data-hero-my-unset')") == "true",
               "[4.5] 관심 게임 미설정 MY 타일 상태 오류")
            pg.click('.hf-quick [data-hero-shortcut="my"]')
            pg.wait_for_timeout(200)
            onboard = pg.evaluate("() => ({hidden: document.querySelector('[data-onboard]').hidden, panel: document.querySelector('[data-onboard-panel]').hidden})")
            ok(not onboard["hidden"] and not onboard["panel"], f"[4.5] 빠른 이동 MY 타일이 관심 게임 설정을 열지 않음: {onboard}")
            pg.click('[data-onboard-game="wuwa"]')
            pg.wait_for_timeout(100)
            pg.click('[data-onboard-done]')
            pg.wait_for_timeout(300)
            picked = pg.evaluate(r"""() => ({
              favs: JSON.parse(localStorage.getItem('nexa:favs:v1')||'[]').map(x => x.slug),
              rows: Array.from(document.querySelectorAll('.hf-rank-row')).map(r => r.getAttribute('data-hf-slug') + ':' + r.getAttribute('data-hf-kind')),
              sub: document.querySelector('[data-hf-rank-sub]').textContent,
              myStat: document.querySelector('.hf-quick .hero-sc--my .hero-sc-stat').textContent
            })""")
            ok(picked["favs"] == ["wuwa"] and picked["rows"][0] == "wuwa:fav" and picked["sub"] == "내 게임 우선" and picked["myStat"] == "내 게임 1개",
               f"[4.5] 온보딩 저장 후 랭킹/MY 타일 즉시 반영 실패: {picked}")
            ctx.close()

            # ============================================================ 5. 다국어 — en / zh-hant
            LANG_EXPECT = {
                "en/": {"rank": "My games first", "quick": "Quick jump", "chip": "WuWa 4.0", "fav": "★ My game", "sub": "Your games first"},
                "zh-hant/": {"rank": "我的遊戲優先排行", "quick": "快速前往", "chip": "鳴潮 4.0", "fav": "★ 我的遊戲", "sub": "你的遊戲優先"},
            }
            import re
            for path, exp in LANG_EXPECT.items():
                for w, h, label in ((390, 844, "390x844"), (1280, 800, "1280x800")):
                    ctx, pg, errors = new_page(browser, f"/{path}", w=w, h=h, theme="light",
                                               favs=[{"slug": "wuwa", "name": "명조", "url": "/wuwa/"}], visited=[], recent=[])
                    tag = f"{path} {label}"
                    ok(not errors, f"[5] {tag} 콘솔/리소스 오류: {errors[:3]}")
                    info = pg.evaluate(HOME_JS)
                    ok(info["overflowX"] == 0, f"[5] {tag} 가로 넘침 {info['overflowX']}px")
                    ok(info["rankTitle"] == exp["rank"] and info["rankSub"] == exp["sub"],
                       f"[5] {tag} 번역 라벨 오류: {info['rankTitle']!r} / {info['rankSub']!r}")
                    ok(info["rows"] and info["rows"][0]["slug"] == "wuwa" and info["rows"][0]["kind"] == "fav" and info["rows"][0]["badge"] == exp["fav"],
                       f"[5] {tag} 내 게임 우선 랭킹/배지 오류: {info['rows'][:2]}")
                    ok(any(hc["term"] == exp["chip"] for hc in info["hotChips"]), f"[5] {tag} 인기 검색 칩 오류: {[c['term'] for c in info['hotChips']]}")
                    ok(info["quick"]["bottom"] <= h, f"[5] {tag} 첫 화면 안에 빠른 이동이 안 들어옴: {info['quick']['bottom']}")
                    ok(all(c["h"] >= 44 for c in info["chips"]), f"[5] {tag} 빠른 칩 44px 미만: {info['chips']}")
                    ok(not re.search(r"[\uac00-\ud7a3]", json.dumps(info, ensure_ascii=False).replace("한국어", "")),
                       f"[5] {tag} 홈 흐름에 번역되지 않은 한국어: {json.dumps(info, ensure_ascii=False)[:160]}")
                    bad_contrast = pg.evaluate(CONTRAST_JS)
                    ok(not bad_contrast, f"[5] {tag} 대비/글자 하한 위반: {bad_contrast[:4]}")
                    bad_touch = pg.evaluate(TOUCH_JS)
                    ok(not bad_touch, f"[5] {tag} 44px 미만 조작: {bad_touch[:4]}")
                    ctx.close()

            # ============================================================ 6. 가짜 시계 — 시간 경과 자동 갱신
            def kst_dt(y, mo, d, h=0, mi=0, s=0) -> datetime:
                return datetime(y, mo, d, h, mi, s, tzinfo=KST)

            ONE_COUPON = {
                "date": "2026-12-21",
                "codes": [["silver", "silver-palace", "SILVERPALACE1214", "2026-12-22T00:59", "official"]],
                "events": [], "news": [], "tasks": None, "taskDefault": [],
            }

            # 6a) 만료 — KST 2026-12-22 00:58:59 에 연 홈, 입력 없이 00:59:00 을 넘기면 마지막 쿠폰 칩 소멸
            ctx, pg, errors = clock_page(browser, base, at=kst_dt(2026, 12, 22, 0, 58, 59),
                                        payload=dict(ONE_COUPON, date="2026-12-22"))
            ok(not errors, f"[6a] 콘솔/리소스 오류: {errors[:3]}")
            s0 = pg.evaluate(CLOCK_STATE_JS)
            ok([c["key"] for c in s0["chips"]] == ["coupon"] and s0["chips"][0]["label"] == "오늘 마감 쿠폰 1",
               f"[6a] 만료 직전 쿠폰 칩 오류: {s0['chips']}")
            ok(not s0["chipsHidden"] and s0["codes"] == "1",
               f"[6a] 만료 직전 타일/칩 상태 오류: codes={s0['codes']} hidden={s0['chipsHidden']}")
            near = [t for t in s0["timerScheduled"] if t["home"] and 900 <= t["delay"] <= 1100 and not t["cleared"] and not t["fired"]]
            ok(len(near) == 1, f"[6a] 다음 마감(1초 뒤)에 단일 setTimeout 타이머가 예약되지 않음: {s0['timerScheduled']}")
            # 중복 타이머 정리 — focus 가 여러 번 와도 경계 타이머는 하나만 남는다.
            cleared_before = sum(1 for t in s0["timerScheduled"] if t["home"] and t["cleared"])
            pg.evaluate("() => { window.dispatchEvent(new Event('focus')); window.dispatchEvent(new Event('focus')); }")
            pg.wait_for_timeout(80)
            dedup = pg.evaluate(CLOCK_STATE_JS)
            pending = [t for t in dedup["timerScheduled"] if t["home"] and 900 <= t["delay"] <= 1100 and not t["cleared"] and not t["fired"]]
            cleared_after = sum(1 for t in dedup["timerScheduled"] if t["home"] and t["cleared"])
            ok(len(pending) == 1 and cleared_after >= cleared_before + 2,
               f"[6a] 중복 타이머가 정리되지 않음: pending={len(pending)} cleared={cleared_before}->{cleared_after}")
            # 사용자 입력·탭 복귀 이벤트 없이 시계만 2초 전진
            pg.evaluate("() => { window.__evtLog = []; }")
            pg.clock.fast_forward(2000)
            pg.wait_for_timeout(150)
            after = pg.evaluate(CLOCK_STATE_JS)
            ok(after["chips"] == [] and after["chipsHidden"],
               f"[6a] 만료 후 마지막 쿠폰 칩이 남음: {after['chips']} hidden={after['chipsHidden']}")
            ok(after["codes"] == "0", f"[6a] 만료 후 쿠폰 타일 숫자 오류: {after['codes']}")
            ok(after["events"] == [], f"[6a] 탭 복귀 이벤트 없이 갱신되지 않음(이벤트 발생): {after['events']}")
            ok(any(t["fired"] for t in after["timerScheduled"]), f"[6a] 예약한 타이머가 발화하지 않음: {after['timerScheduled']}")
            ctx.close()

            # 6b) 24시간 진입 — 2026-12-21 00:58:59 에는 없던 쿠폰 칩이 00:59:00(24h 전 경계)에 반영
            ctx, pg, errors = clock_page(browser, base, at=kst_dt(2026, 12, 21, 0, 58, 59),
                                        payload=dict(ONE_COUPON, date="2026-12-21"))
            ok(not errors, f"[6b] 콘솔/리소스 오류: {errors[:3]}")
            s0 = pg.evaluate(CLOCK_STATE_JS)
            ok(s0["chips"] == [] and s0["chipsHidden"], f"[6b] 24시간 전인데 쿠폰 칩이 미리 표시됨: {s0['chips']}")
            ok(s0["codes"] == "1", f"[6b] 만료 전 타일 쿠폰 수 오류: {s0['codes']}")
            near = [t for t in s0["timerScheduled"] if t["home"] and 900 <= t["delay"] <= 1100 and not t["cleared"] and not t["fired"]]
            ok(len(near) == 1, f"[6b] 24시간 진입 경계(1초 뒤)에 단일 타이머가 예약되지 않음: {s0['timerScheduled']}")
            pg.clock.fast_forward(2000)
            pg.wait_for_timeout(150)
            after = pg.evaluate(CLOCK_STATE_JS)
            ok([c["key"] for c in after["chips"]] == ["coupon"] and after["chips"][0]["label"] == "오늘 마감 쿠폰 1",
               f"[6b] 24시간 진입 후 쿠폰 칩이 반영되지 않음: {after['chips']}")
            ok(not after["chipsHidden"], f"[6b] 24시간 진입 후 칩 영역이 숨김 상태: {after['chipsHidden']}")
            ctx.close()

            # 6c) KST 자정 — 타일(tasksInfo)을 먼저 갱신한 뒤 칩을 다시 계산, 같은 시각 새로 연 화면과 일치
            payload_c = {
                "date": "2026-12-21",
                "codes": [
                    ["silver", "silver-palace", "SILVERPALACE1214", "2026-12-22T00:59", "official"],
                    ["starrail", "starrail", "TODAYONLY", "2026-12-21", "official"],
                ],
                "events": [], "news": [],
                "tasks": {"lol": {"d": ["d1", "d2"], "w": ["w1"]}},
                "taskDefault": ["lol"],
            }
            store_c = {"nexa:my:tasks:v1": json.dumps({
                "region": "asia", "userConfigured": True, "games": {"lol": True},
                "dayKeys": {"lol": "2026-12-21"}, "weekKeys": {"lol": "2026-12-21"},
                "dailyDone": {"lol:d1": True}, "weeklyDone": {},
            }, ensure_ascii=False)}
            ctx, pg, errors = clock_page(browser, base, at=kst_dt(2026, 12, 21, 23, 59, 30),
                                        payload=payload_c, store_items=store_c)
            ok(not errors, f"[6c] 콘솔/리소스 오류: {errors[:3]}")
            s0 = pg.evaluate(CLOCK_STATE_JS)
            ok(s0["codes"] == "2" and s0["tasks"] == "2",
               f"[6c] 자정 전 타일 숫자 오류: codes={s0['codes']} tasks={s0['tasks']}")
            bchips = {c["key"]: c["label"] for c in s0["chips"]}
            ok(bchips.get("coupon") == "오늘 마감 쿠폰 2" and bchips.get("tasks") == "남은 숙제 2",
               f"[6c] 자정 전 빠른 칩 오류: {bchips}")
            near = [t for t in s0["timerScheduled"] if t["home"] and 29000 <= t["delay"] <= 31000 and not t["cleared"] and not t["fired"]]
            ok(len(near) == 1, f"[6c] 다음 KST 자정(30초 뒤)에 단일 타이머가 예약되지 않음: {s0['timerScheduled']}")
            pg.evaluate("() => { window.__evtLog = []; }")
            pg.clock.fast_forward(35000)
            pg.wait_for_timeout(150)
            after = pg.evaluate(CLOCK_STATE_JS)
            achips = {c["key"]: c["label"] for c in after["chips"]}
            ok(after["codes"] == "1" and after["tasks"] == "3",
               f"[6c] 자정 후 타일 숫자 오류: codes={after['codes']} tasks={after['tasks']}")
            ok(achips.get("coupon") == "오늘 마감 쿠폰 1" and achips.get("tasks") == "남은 숙제 3",
               f"[6c] 자정 후 칩이 타일 갱신을 반영하지 않음(타일→칩 순서): {achips}")
            ok(after["events"] == [], f"[6c] 탭 복귀 이벤트 없이 갱신되지 않음: {after['events']}")
            ctx.close()

            # 같은 시각(2026-12-22 00:00:05)에 새로 연 화면과 비교
            ctx2, pg2, errors2 = clock_page(browser, base, at=kst_dt(2026, 12, 22, 0, 0, 5),
                                            payload=payload_c, store_items=store_c)
            ok(not errors2, f"[6c] 새로 연 화면 콘솔 오류: {errors2[:3]}")
            fresh = pg2.evaluate(CLOCK_STATE_JS)
            fchips = {c["key"]: c["label"] for c in fresh["chips"]}
            ok(fresh["codes"] == after["codes"] and fresh["tasks"] == after["tasks"],
               f"[6c] 열어 둔 화면과 새로 연 화면의 타일 숫자가 다름: open={after['codes']},{after['tasks']} fresh={fresh['codes']},{fresh['tasks']}")
            ok(fchips == achips,
               f"[6c] 열어 둔 화면과 새로 연 화면의 칩이 다름: open={achips} fresh={fchips}")
            ctx2.close()

            browser.close()
    finally:
        srv.shutdown()

    print(f"[069-E] 홈 한 화면 흐름 브라우저 검사 {checks}건 · {'OK' if not problems else '실패 ' + str(len(problems))}")
    for problem in problems[:40]:
        print("  -", problem, file=sys.stderr)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
