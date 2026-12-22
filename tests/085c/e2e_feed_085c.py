#!/usr/bin/env python3
"""085-C /feed/ 필터벽·반복문구 대수술 — Playwright E2E (로컬 dist, 390×844 · 1280×800, light/dark).

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu \
      python3 tests/085c/e2e_feed_085c.py [--dist dist]

검증 항목
- 390×844: 첫 업데이트 카드 y < 950 · 게임 칩 1줄 가로 스크롤 · 구분 세그먼트 1줄 ·
  검색+보기+초기화 한 행 · 도구바 압축 · 가로 넘침 0 · 깨진 이미지 0 · pageerror 0
- 카드 확인 시각 반복 제거(.checked 0) · 상단 #feed-stamp 1줄 · 컴팩트 읽음 토글(44px)
- 12px 미만 글자 0 (390·1280, light·dark) · pills 71→≤45
- 상호작용: 읽음 토글·저장·해제 / 구분·검색·초기화 / 간단히 보기 / 전체·내 게임(066-E) /
  내 게임 칩 필터(068-E) / #of-dock 활성(082)
"""
from __future__ import annotations

import argparse
import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]

passed = failed = 0


def check(name: str, cond: bool) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


MEASURE_JS = r"""
() => {
  const vis = (el) => {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return r.width >= 2 && r.height >= 2 && cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) !== 0;
  };
  const txt = (el) => (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
  const all = [...document.querySelectorAll('body *')].filter(vis);
  // pills (084-C 감사와 같은 휴리스틱)
  const pillRe = /(pill|badge|chip|tag|eyebrow|kicker|status|count|counter|label|meta|dot|stamp|ribbon)/i;
  let pillCount = 0;
  for (const el of all) {
    const cs = getComputedStyle(el);
    const cls = (typeof el.className === 'string' ? el.className : '');
    const br = parseFloat(cs.borderTopLeftRadius) || 0;
    const h = el.getBoundingClientRect().height;
    const isPill = (br >= 999 || (br >= h / 2 - 1 && h <= 44 && br >= 10)) && el.children.length <= 1;
    const isBadgeCls = pillRe.test(cls) && el.children.length <= 1 && txt(el).length > 0 && txt(el).length < 40;
    if ((isPill || isBadgeCls) && txt(el).length > 0 && txt(el).length <= 40) pillCount++;
  }
  // 12px 미만 글자
  let tiny = 0;
  for (const el of all) {
    if (el.children.length !== 0) continue;
    const t = txt(el);
    if (t.length < 2) continue;
    if (parseFloat(getComputedStyle(el).fontSize) < 12) tiny++;
  }
  const cards = [...document.querySelectorAll('#feed-groups article.fd')];
  const first = cards[0];
  const title = first ? first.querySelector('.fd-title') : null;
  const ry = (el) => el ? Math.round(el.getBoundingClientRect().top + window.scrollY) : null;
  const gc = document.getElementById('chips-game');
  const tc = document.getElementById('chips-type');
  const rows = (box) => box ? new Set([...box.children].map(c => Math.round(c.getBoundingClientRect().top))).size : 0;
  const tools = document.querySelector('.fd-tools');
  const dock = document.getElementById('of-dock');
  const activeDock = dock ? dock.querySelector('a[aria-current="page"]') : null;
  const reset = document.getElementById('feed-reset');
  const h = (sel) => { const e = document.querySelector(sel); return e ? Math.round(e.getBoundingClientRect().height * 10) / 10 : 0; };
  return {
    docH: Math.round(document.documentElement.scrollHeight),
    overflowX: Math.round(document.documentElement.scrollWidth - document.documentElement.clientWidth),
    broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length,
    pillCount, tiny,
    cardCount: cards.length,
    firstY: ry(first), titleY: ry(title),
    game: gc ? { rows: rows(gc), h: Math.round(gc.getBoundingClientRect().height), sw: gc.scrollWidth, cw: gc.clientWidth, ovx: getComputedStyle(gc).overflowX, n: gc.children.length } : null,
    type: tc ? { rows: rows(tc), h: Math.round(tc.getBoundingClientRect().height), n: tc.children.length } : null,
    toolsH: tools ? Math.round(tools.getBoundingClientRect().height) : null,
    dockDisplay: dock ? getComputedStyle(dock).display : 'none',
    dockActive: activeDock ? activeDock.getAttribute('href') : '',
    resetHidden: reset ? !!reset.hidden : null,
    resetH: reset && !reset.hidden ? Math.round(reset.getBoundingClientRect().height) : 0,
    checkedSpans: document.querySelectorAll('#feed-groups .checked').length,
    stamp: (document.getElementById('feed-stamp') || {}).textContent || '',
    readBtns: cards.filter(c => c.querySelector('.fd-read-btn')).length,
    tops: {
      g: h('article.fd .fd-g'), hub: h('article.fd .fd-foot .hub'), src: h('article.fd .fd-foot .srcs a'),
      chip: h('#chips-game .fd-chip'), q: h('#feed-q'), read: h('article.fd .fd-read-btn')
    }
  };
}
"""

FAVS5 = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"},
])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    args = ap.parse_args()
    dist = Path(args.dist).resolve()

    handler = functools.partial(Quiet, directory=str(dist))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    def new_ctx(browser, w, h, theme, favs=None):
        ctx = browser.new_context(viewport={"width": w, "height": h})
        init = f"try{{localStorage.setItem('nexa:feed:theme','{theme}');"
        if favs is not None:
            init += f"localStorage.setItem('nexa:favs:v1', {json.dumps(favs)});"
        init += "}catch(e){}"
        ctx.add_init_script(init)
        ctx.route("**/*", lambda r: r.continue_() if (r.request.url.startswith(base) or r.request.url.startswith("data:") or r.request.url.startswith("blob:")) else r.abort())
        return ctx

    configs = [
        ("390x844-light", 390, 844, "light"),
        ("390x844-dark", 390, 844, "dark"),
        ("1280x800-light", 1280, 800, "light"),
        ("1280x800-dark", 1280, 800, "dark"),
    ]
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ---------------------------------------------------- 1. 레이아웃·하한 (기본 = 즐겨찾기 0)
            for name, w, h, theme in configs:
                ctx = new_ctx(browser, w, h, theme)
                page = ctx.new_page()
                errs: list[str] = []
                page.on("pageerror", lambda e: errs.append(str(e)[:160]))
                page.goto(base + "/feed/", wait_until="load", timeout=30000)
                page.wait_for_selector("#feed-groups article.fd", timeout=10000)
                page.wait_for_timeout(500)
                m = page.evaluate(MEASURE_JS)

                check(f"[{name}] pageerror 0", len(errs) == 0)
                check(f"[{name}] 가로 넘침 0 · 깨진 이미지 0", m["overflowX"] == 0 and m["broken"] == 0)
                check(f"[{name}] 12px 미만 글자 0 ({m['tiny']})", m["tiny"] == 0)
                check(f"[{name}] pills ≤ 45 ({m['pillCount']})", m["pillCount"] <= 45)
                check(f"[{name}] 카드 {m['cardCount']}장 · 확인 시각 반복 0(.checked) · 상단 메타 1줄",
                      m["cardCount"] >= 10 and m["checkedSpans"] == 0
                      and "2026-12-17 09:20" in m["stamp"] and "2026-12-16 10:00" in m["stamp"])
                check(f"[{name}] 카드마다 읽음 토글 1개({m['readBtns']}/{m['cardCount']})",
                      m["readBtns"] == m["cardCount"])
                check(f"[{name}] 게임 칩 1줄({m['game']['n']}개, rows={m['game']['rows']}) · 구분 세그먼트 1줄({m['type']['n']}개, rows={m['type']['rows']})",
                      m["game"]["rows"] == 1 and m["type"]["rows"] == 1
                      and m["game"]["n"] >= 10 and m["type"]["n"] == 5)
                check(f"[{name}] 기본 상태 필터 초기화 숨김", m["resetHidden"] is True)
                if w <= 480:
                    check(f"[{name}] 첫 업데이트 카드 y < 950 ({m['firstY']}) · 제목 y < 950 ({m['titleY']})",
                          m["firstY"] is not None and m["firstY"] < 950 and m["titleY"] < 950)
                    check(f"[{name}] 게임 칩 가로 스크롤(overflow-x auto, {m['game']['sw']}>{m['game']['cw']})",
                          m["game"]["ovx"] == "auto" and m["game"]["sw"] > m["game"]["cw"])
                    check(f"[{name}] 도구바 압축 높이 ≤ 200 ({m['toolsH']}, 이전 437)", m["toolsH"] is not None and m["toolsH"] <= 200)
                    check(f"[{name}] #of-dock 활성 = /feed/ (display={m['dockDisplay']})",
                          m["dockDisplay"] == "grid" and "/feed/" in (m["dockActive"] or ""))
                    t = m["tops"]
                    check(f"[{name}] 44px 터치 타깃(게임·허브·출처·칩·검색·읽음) {t}",
                          all(v >= 44 for v in t.values()))
                else:
                    check(f"[{name}] 첫 업데이트 카드 y < 1000 ({m['firstY']})", m["firstY"] is not None and m["firstY"] < 1000)
                    check(f"[{name}] #of-dock 숨김", m["dockDisplay"] == "none")
                ctx.close()

            # ---------------------------------------------------- 2. 상호작용 (390 light)
            ctx = new_ctx(browser, 390, 844, "light")
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)[:160]))
            page.goto(base + "/feed/", wait_until="load", timeout=30000)
            page.wait_for_selector("#feed-groups article.fd", timeout=10000)
            page.wait_for_timeout(400)

            # 읽음 토글
            first = page.locator("#feed-groups article.fd").first
            fid = first.get_attribute("data-id")
            first.locator(".fd-read-btn").click()
            page.wait_for_timeout(250)
            rd = page.evaluate("""(id) => {
              const c = document.querySelector('#feed-groups article.fd[data-id="' + id + '"]');
              const b = c.querySelector('.fd-read-btn');
              const sr = b.querySelector('.fd-sr');
              return { cls: c.className, tag: (c.querySelector('.fd-read-tag')||{}).textContent||'',
                pressed: b.getAttribute('aria-pressed'), text: b.textContent, sr: sr?sr.textContent:'',
                stored: JSON.parse(localStorage.getItem('nexa:feed:read:v1')||'{}')[id]||0,
                h: Math.round(b.getBoundingClientRect().height) };
            }""", fid)
            check("읽음 토글: is-read · 읽음 태그 · aria-pressed · 문구 유지 · 저장 · 44px",
                  "is-read" in rd["cls"] and rd["tag"] == "읽음" and rd["pressed"] == "true"
                  and "읽음 취소" in rd["text"] and rd["stored"] > 0 and rd["h"] >= 44)
            page.reload(wait_until="load")
            page.wait_for_selector("#feed-groups article.fd", timeout=10000)
            check("읽음 토글: 새로고침 후 유지",
                  page.evaluate("(id) => document.querySelector('#feed-groups article.fd[data-id=\"' + id + '\"]').classList.contains('is-read')", fid) is True)
            page.locator(f'#feed-groups article.fd[data-id="{fid}"] .fd-read-btn').click()
            page.wait_for_timeout(200)
            check("읽음 토글: 해제",
                  page.evaluate("(id) => { const c=document.querySelector('#feed-groups article.fd[data-id=\"' + id + '\"]'); return !c.classList.contains('is-read') && c.querySelector('.fd-read-btn').querySelector('.fd-sr').textContent === '읽음 표시'; }", fid) is True)

            # 구분 필터 · 초기화
            total = page.locator("#feed-groups article.fd").count()
            page.locator('#chips-type .fd-chip[data-t="patch"]').click()
            page.wait_for_timeout(200)
            st = page.evaluate("""() => ({n: document.querySelectorAll('#feed-groups article.fd').length,
              allPatch: [...document.querySelectorAll('#feed-groups article.fd')].every(c => c.getAttribute('data-t') === 'patch'),
              resetHidden: document.getElementById('feed-reset').hidden,
              activeHidden: document.getElementById('feed-active').hidden,
              resetH: Math.round(document.getElementById('feed-reset').getBoundingClientRect().height) })""")
            check(f"구분 필터(패치): {st['n']}/{total}건 · data-t 모두 patch · 초기화 노출(44px) · 활성 필터 바",
                  st["n"] > 0 and st["n"] < total and st["allPatch"] and st["resetHidden"] is False
                  and st["resetH"] >= 44 and st["activeHidden"] is False)
            page.locator("#feed-reset").click()
            page.wait_for_timeout(200)
            check("필터 초기화: 전체 복귀 · 초기화 다시 숨김",
                  page.locator("#feed-groups article.fd").count() == total
                  and page.evaluate("() => document.getElementById('feed-reset').hidden") is True)

            # 검색
            page.fill("#feed-q", "원신")
            page.wait_for_timeout(250)
            sq = page.evaluate("() => ({n: document.querySelectorAll('#feed-groups article.fd').length, resetHidden: document.getElementById('feed-reset').hidden})")
            check(f"검색 '원신': 결과 {sq['n']}건 · 초기화 노출",
                  0 < sq["n"] < total and sq["resetHidden"] is False)
            page.locator("#feed-q-clear").click()
            page.wait_for_timeout(200)
            check("검색 지우기: 전체 복귀", page.locator("#feed-groups article.fd").count() == total)

            # 간단히 보기
            page.locator('#feed-density [data-feed-density="compact"]').click()
            page.wait_for_timeout(200)
            cp = page.evaluate("""() => ({
              compact: document.getElementById('feed-groups').classList.contains('is-compact'),
              hubDisplay: getComputedStyle(document.querySelector('#feed-groups article.fd .fd-foot .hub')).display,
              readVisible: getComputedStyle(document.querySelector('#feed-groups article.fd .fd-read-btn')).display !== 'none',
              line2: getComputedStyle(document.querySelector('#feed-groups article.fd .fd-changes li:nth-child(2)')).display
            })""")
            check("간단히 보기: is-compact · 둘째 줄·허브 숨김 · 읽음 토글 유지",
                  cp["compact"] and cp["hubDisplay"] == "none" and cp["readVisible"]
                  and cp["line2"] == "none")
            page.locator('#feed-density [data-feed-density="full"]').click()
            page.wait_for_timeout(200)
            check("자세히 보기 복귀",
                  page.evaluate("() => !document.getElementById('feed-groups').classList.contains('is-compact')") is True)

            check("상호작용 중 pageerror 0", len(errs) == 0)
            ctx.close()

            # ---------------------------------------------------- 3. 066-E/068-E: 내 게임 토글·칩 필터 (즐겨찾기 5)
            ctx = new_ctx(browser, 390, 844, "light", favs=FAVS5)
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)[:160]))
            page.goto(base + "/feed/", wait_until="load", timeout=30000)
            page.wait_for_selector("#feed-groups article.fd", timeout=10000)
            page.wait_for_timeout(400)
            page.locator('#of-scope [data-of-scope="fav"]').click()
            page.wait_for_timeout(300)
            sc = page.evaluate("""() => ({scope: localStorage.getItem('nexa:feed:scope:v1'),
              pressed: document.querySelector('#of-scope [data-of-scope="fav"]').getAttribute('aria-pressed'),
              games: [...document.querySelectorAll('#feed-groups article.fd')].map(c => c.getAttribute('data-g'))})""")
            favset = {"silver-palace", "genshin", "wuwa", "starrail", "lol"}
            check("066-E 전체/내 게임: scope=fav 저장 · aria-pressed · 내 게임만 표시",
                  sc["scope"] == "fav" and sc["pressed"] == "true" and len(sc["games"]) > 0
                  and all(g in favset for g in sc["games"]))
            page.reload(wait_until="load")
            page.wait_for_selector("#feed-groups article.fd", timeout=10000)
            check("066-E 새로고침 후 내 게임 범위 복원",
                  page.evaluate("() => localStorage.getItem('nexa:feed:scope:v1')") == "fav"
                  and page.get_attribute('#of-scope [data-of-scope="fav"]', "aria-pressed") == "true")
            page.locator('#of-fav-row [data-of-game="wuwa"]').click()
            page.wait_for_timeout(300)
            ww = page.evaluate("() => ({game: window.__NEXAFEED__.getState().game, games: [...document.querySelectorAll('#feed-groups article.fd')].map(c => c.getAttribute('data-g'))})")
            check("068-E 내 게임 칩 필터: wuwa · 명조 카드만",
                  ww["game"] == "wuwa" and len(ww["games"]) > 0 and all(g == "wuwa" for g in ww["games"]))
            page.locator('#of-scope [data-of-scope="all"]').click()
            page.wait_for_timeout(300)
            check("전체 보기 복귀(scope=all 저장)",
                  page.evaluate("() => localStorage.getItem('nexa:feed:scope:v1')") == "all"
                  and page.get_attribute('#of-scope [data-of-scope="all"]', "aria-pressed") == "true")
            page.locator('#chips-game .fd-chip[data-g="all"]').click()
            page.wait_for_timeout(300)
            check("게임 전체 칩 복귀(카드 10장 이상)",
                  page.locator("#feed-groups article.fd").count() >= 10)
            check("내 게임 흐름 pageerror 0", len(errs) == 0)
            ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
