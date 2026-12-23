#!/usr/bin/env python3
"""087-B /tft/ · /lol/ 허브 2중 탭·필터벽 대수술 — Playwright E2E (로컬 dist, 390×844 · 1280×800, light/dark).

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu \
      python3 tests/087b/e2e_hubs_087b.py [--dist dist]

검증 요약
- /lol/: 2차 탭 바(nav.b073-nav) 없음 · role=tablist 1개 · 첫 챔피언 카드 y<800(390)·y<760(1280)
  · 필터 바 높이 <=90(390, 초기) · 필터 칩 1줄 가로 스크롤 · 칩 44px
  · 역할 칩 → 7명/초기화 노출 → 초기화 24명 복원 · 탭 전환 시 eyebrow/제목 갱신
- /tft/: nav.b073-nav 없음 · 첫 덱 카드 y<800(390)·y<700(1280) · h1 2줄 의도 분리
  · #tft-sum 11종 · strip-decks 3개(가로 스크롤 없음) · trait-fold 접힘→펼침→특성 5덱 필터
  · 칩 44px · 덱 도구줄 1줄 가로 스크롤(390) · 보조 도구 3개는 티어표 아래
- 공통: 가로 넘침 0 · pageerror 0 · 로컬 깨진 이미지 0 (외부 CDN 차단은 제외)
"""
from __future__ import annotations

import argparse
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]

passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


JS = r"""
() => {
  const inClosedDetails = e => { const d = e.closest('details'); return !!d && !d.open && !e.closest('summary'); };
  const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.display !== 'none' && s.visibility !== 'hidden' && !inClosedDetails(e); };
  const y = e => e ? Math.round(e.getBoundingClientRect().top + scrollY) : null;
  const h = e => e ? Math.round(e.getBoundingClientRect().height * 10) / 10 : null;
  const q = s => document.querySelector(s);
  const hscroll = [...document.querySelectorAll('body *')].filter(vis).filter(e => {
    const s = getComputedStyle(e); return (s.overflowX === 'auto' || s.overflowX === 'scroll') && e.scrollWidth > e.clientWidth + 2;
  }).map(e => (e.id ? '#' + e.id : e.className.split(' ')[0]));
  const pills = [...document.querySelectorAll('.chip,.nx-chip,.badge,.pill,.nx-badge,.tag')].filter(vis).length;
  const tabs = [...document.querySelectorAll('.nx-tab,[role=tab]')].filter(vis).length;
  const h1 = q('h1');
  const h1cs = h1 ? getComputedStyle(h1) : null;
  const localBroken = [...document.images].filter(i => {
    const src = i.currentSrc || i.src || '';
    return i.complete && i.naturalWidth === 0 && !/^https?:\/\//.test(src);
  }).length;
  const chipMin = Math.min(...[...document.querySelectorAll('.filter-bar .chip, .deck-chipscroll .chip')].filter(vis).map(e => e.getBoundingClientRect().height));
  return {
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    docH: document.documentElement.scrollHeight,
    b073: !!q('nav.b073-nav'),
    tablists: document.querySelectorAll('[role=tablist]').length,
    tabs,
    pills,
    hscroll,
    localBroken,
    chipMin: isFinite(chipMin) ? Math.round(chipMin * 10) / 10 : null,
    // lol
    firstCardY: y(q('#champ-grid .cp')),
    filterBarH: h(q('.filter-bar')),
    filterScrollSW: q('.filter-scroll') ? q('.filter-scroll').scrollWidth : null,
    filterScrollCW: q('.filter-scroll') ? q('.filter-scroll').clientWidth : null,
    eyebrowText: q('#hero-eyebrow') ? q('#hero-eyebrow').innerText.trim() : null,
    modeChip: !!q('#hero-mode-chip'),
    cards: document.querySelectorAll('#champ-grid .cp').length,
    // tft
    firstDeckY: y(q('#deck-rows .deck')),
    h1Lines: h1 ? Math.round(h1.getBoundingClientRect().height / (parseFloat(h1cs.lineHeight) || 1)) : null,
    h1Break: q('.tft-h1-line') ? getComputedStyle(q('.tft-h1-line')).display : null,
    sumText: q('#tft-sum') ? q('#tft-sum').innerText.replace(/\s+/g, ' ').trim() : null,
    stripDecks: document.querySelectorAll('#strip-decks li').length,
    stripOverflow: q('#strip-decks') ? q('#strip-decks').scrollWidth - q('#strip-decks').clientWidth : null,
    traitOpen: q('#trait-fold') ? q('#trait-fold').open : null,
    traitSummaryH: h(q('.trait-fold > summary')),
    traitScrollSW: q('#trait-filters') ? q('#trait-filters').scrollWidth : null,
    deckChipSW: q('.deck-chipscroll') ? q('.deck-chipscroll').scrollWidth : null,
    deckChipCW: q('.deck-chipscroll') ? q('.deck-chipscroll').clientWidth : null,
    deckRows: document.querySelectorAll('#deck-rows .deck').length,
    order: ['#deck-rows', '#b070-contest', '#b071-units', '#b072-pivot'].map(s => y(q(s))),
    jumpBtnH: h(q('.tft-jump button')),
    headerChip: !!q('header .nx-chip--data'),
    fold19: (() => {
      const strip = q('section.nx-strip'); if (!strip) return null;
      const clone = strip.cloneNode(true); clone.querySelectorAll('details').forEach(d => d.remove());
      return (clone.innerText.match(/19\.2/g) || []).length;
    })(),
  };
}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    args = ap.parse_args()
    dist = Path(args.dist)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(dist)))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for theme in ("light", "dark"):
            for w, hh in ((390, 844), (1280, 800)):
                ctx = browser.new_context(viewport={"width": w, "height": hh}, device_scale_factor=1)
                ctx.add_init_script(
                    f"try{{localStorage.setItem('nexa:theme:v1','{theme}');"
                    f"localStorage.setItem('nexa:lol:theme','{theme}');"
                    f"localStorage.setItem('nexa:tft:theme','{theme}');}}catch(e){{}}"
                )
                tag = f"{theme}/{w}"
                # ---------------- LoL ----------------
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) or r.request.url.startswith("data:") else r.abort())
                page.goto(base + "/lol/", wait_until="load")
                page.wait_for_timeout(700)
                d = page.evaluate(JS)
                check(f"lol {tag} 가로 넘침 0", d["overflow"] == 0, str(d["overflow"]))
                check(f"lol {tag} pageerror 0", len(errs) == 0, str(errs[:2]))
                check(f"lol {tag} 로컬 깨진 이미지 0", d["localBroken"] == 0, str(d["localBroken"]))
                check(f"lol {tag} 2차 탭 바(nav.b073-nav) 없음", d["b073"] is False)
                check(f"lol {tag} 탭 바 1개·탭 6개", d["tablists"] == 1 and d["tabs"] == 6, f"{d['tablists']}/{d['tabs']}")
                check(f"lol {tag} 헤더 모드 chip 없음 · eyebrow 1곳",
                      d["modeChip"] is False and d["eyebrowText"] == "증바람 ARAM MAYHEM · 패치 26.24", str(d["eyebrowText"]))
                check(f"lol {tag} 첫 챔피언 카드가 첫 화면 가까이",
                      d["firstCardY"] is not None and d["firstCardY"] < (800 if w == 390 else 760), str(d["firstCardY"]))
                check(f"lol {tag} 필터 칩 44px 이상", d["chipMin"] is not None and d["chipMin"] >= 44, str(d["chipMin"]))
                if w == 390:
                    check("lol 390 필터 바 높이 <= 95(초기)", d["filterBarH"] is not None and d["filterBarH"] <= 95, str(d["filterBarH"]))
                    check("lol 390 필터 칩 1줄 가로 스크롤",
                          d["filterScrollSW"] is not None and d["filterScrollSW"] > d["filterScrollCW"] + 2,
                          f"{d['filterScrollSW']}/{d['filterScrollCW']}")
                    check("lol 390 가로 스크롤은 의도한 2곳(흐름 스텝·필터 칩)뿐",
                          set(d["hscroll"]) <= {"filter-scroll", "d068-steps"}, str(d["hscroll"]))
                    # 상호작용: 역할 칩 → 7명 · 초기화 노출 → 초기화 → 24명
                    page.evaluate("document.querySelectorAll('#role-filters .chip')[2].click()")
                    page.wait_for_timeout(200)
                    c1 = page.evaluate("document.querySelectorAll('#champ-grid .cp').length")
                    reset_shown = page.evaluate("!document.getElementById('filter-reset').hidden")
                    page.click("#filter-reset")
                    page.wait_for_timeout(200)
                    c2 = page.evaluate("document.querySelectorAll('#champ-grid .cp').length")
                    check("lol 390 역할 칩 필터 → 7명 · 초기화 → 24명 복원", c1 == 7 and reset_shown and c2 == 24, f"{c1}/{reset_shown}/{c2}")
                else:
                    check("lol 1280 가로 스크롤 없음", d["hscroll"] == [], str(d["hscroll"]))
                # 탭 전환 시 eyebrow 갱신
                page.evaluate("setTab('solo')")
                page.wait_for_timeout(200)
                check(f"lol {tag} 탭 전환 eyebrow 갱신(협곡)",
                      page.evaluate("document.getElementById('hero-eyebrow').innerText.trim()") == "협곡 솔로 랭크 · 패치 26.24")
                page.close()

                # ---------------- TFT ----------------
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) or r.request.url.startswith("data:") else r.abort())
                page.goto(base + "/tft/", wait_until="load")
                page.wait_for_timeout(700)
                d = page.evaluate(JS)
                check(f"tft {tag} 가로 넘침 0", d["overflow"] == 0, str(d["overflow"]))
                check(f"tft {tag} pageerror 0", len(errs) == 0, str(errs[:2]))
                check(f"tft {tag} 로컬 깨진 이미지 0", d["localBroken"] == 0, str(d["localBroken"]))
                check(f"tft {tag} 2차 탭 바(nav.b073-nav) 없음", d["b073"] is False)
                check(f"tft {tag} 탭 4개", d["tabs"] == 4, str(d["tabs"]))
                check(f"tft {tag} 첫 덱 카드가 첫 화면 가까이",
                      d["firstDeckY"] is not None and d["firstDeckY"] < (800 if w == 390 else 700), str(d["firstDeckY"]))
                check(f"tft {tag} h1 2줄 의도 분리(둘째 줄 block)", d["h1Lines"] == 2 and d["h1Break"] == "block",
                      f"lines={d['h1Lines']} break={d['h1Break']}")
                check(f"tft {tag} #tft-sum 11종·9종 아님",
                      d["sumText"] is not None and "11종" in d["sumText"] and "9종" not in d["sumText"], str(d["sumText"]))
                check(f"tft {tag} strip-decks 3개 · 넘침 없음",
                      d["stripDecks"] == 3 and d["stripOverflow"] is not None and d["stripOverflow"] <= 2,
                      f"n={d['stripDecks']} ov={d['stripOverflow']}")
                check(f"tft {tag} 특성 필터 기본 접힘 · summary 44px",
                      d["traitOpen"] is False and (d["traitSummaryH"] or 0) >= 44, f"open={d['traitOpen']} h={d['traitSummaryH']}")
                check(f"tft {tag} 접힌 상태 알약 수 <= 8", d["pills"] <= 8, str(d["pills"]))
                check(f"tft {tag} 덱 칩 44px 이상", d["chipMin"] is not None and d["chipMin"] >= 44, str(d["chipMin"]))
                check(f"tft {tag} 보조 도구 3개는 티어표 아래",
                      all(v is not None for v in d["order"]) and d["order"] == sorted(d["order"]), str(d["order"]))
                check(f"tft {tag} 헤더 공식 패치 알약 없음 · 접힌 hero 19.2 1곳",
                      d["headerChip"] is False and d["fold19"] == 1, f"chip={d['headerChip']} n19={d['fold19']}")
                check(f"tft {tag} 바로가기 버튼 44px", (d["jumpBtnH"] or 0) >= 44, str(d["jumpBtnH"]))
                if w == 390:
                    check("tft 390 덱 칩 스크롤 1줄(티어+운영)",
                          d["deckChipSW"] is not None and d["deckChipSW"] > d["deckChipCW"] + 2,
                          f"{d['deckChipSW']}/{d['deckChipCW']}")
                    check("tft 390 가로 스크롤은 덱 칩 1줄뿐", d["hscroll"] == ["deck-chipscroll"], str(d["hscroll"]))
                    # 특성 필터 펼침 → 특성 하나 클릭 → 5덱
                    page.click("#trait-fold > summary")
                    page.wait_for_timeout(250)
                    opened = page.evaluate("({open: document.getElementById('trait-fold').open, sw: document.getElementById('trait-filters').scrollWidth, cw: document.getElementById('trait-filters').clientWidth})")
                    page.evaluate("document.querySelector('#trait-filters .chip[data-t=\"전쟁기계\"]').click()")
                    page.wait_for_timeout(250)
                    nrows = page.evaluate("document.querySelectorAll('#deck-rows .deck').length")
                    cur = page.evaluate("document.getElementById('trait-fold-cur').textContent")
                    check("tft 390 trait-fold 펼침 → 특성 1줄 스크롤 · 전쟁기계 5덱 · summary 라벨 갱신",
                          opened["open"] and opened["sw"] > opened["cw"] + 2 and nrows == 5 and cur == "전쟁기계",
                          f"{opened} rows={nrows} cur={cur}")
                else:
                    check("tft 1280 가로 스크롤 없음(접힘 상태)", d["hscroll"] == [], str(d["hscroll"]))
                page.close()
                ctx.close()
        browser.close()

    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
