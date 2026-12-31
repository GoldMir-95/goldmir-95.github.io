#!/usr/bin/env python3
"""087-C 홈·가이드 목록 말줄임·중복 정리 — Playwright e2e (로컬 dist, 외부 요청 차단).

390×844 · 1280×800 × 라이트/다크 (/ko/, /ko/guides/) + en·zh-hant 390 확인:
- 가로 넘침 0 · 깨진 이미지 0 · JS 오류 0
- /ko/guides/: 카드 28 · 그룹 7 · 필터 칩 8 · 요약 클램프 0 · '…' 0 ·
  .guide-game 0 · '읽기 →' 0 · H1 span 사이 공백 · 첫 카드 y < 330 ·
  필터 클릭 시 해당 게임만 노출(aria-pressed 전환) · .guide-stats 링크 9개 · FAQ 3
- /ko/: 카드 14 · 대체 커버 이름 0 · 모노그램 0(104-B 제거) · 카드당 칩 ≤ 2 · '+1' 11 ·
  도구 6 · 설명 의도외 잘림 0(클램프 규칙 제외) · 도구 제목 잘림 0
실행: LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu python3 tests/087c/e2e_home_guides_087c.py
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


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


ap = argparse.ArgumentParser()
ap.add_argument("--dist", default=str(ROOT / "dist"))
ap.add_argument("--shots", default=str(ROOT.parent / "uxui-087c-shots" / "e2e"))
args = ap.parse_args()
DIST = Path(args.dist)
OUT = Path(args.shots)
OUT.mkdir(parents=True, exist_ok=True)

srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(DIST)))
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{port}"


def route(r):
    u = r.request.url
    if u.startswith(base) or u.startswith("data:") or u.startswith("blob:"):
        r.continue_()
    else:
        r.abort()


HOME_JS = r"""() => {
  const txt = el => (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
  const cards = [...document.querySelectorAll('.nh-card')];
  const chipsPer = cards.map(c => c.querySelectorAll('.nh-chip').length);
  const clipped = (el) => el.scrollHeight > el.clientHeight + 2;
  const descs = [...document.querySelectorAll('.nh-tool-desc')];
  const titles = [...document.querySelectorAll('.nh-tool-title')];
  const imgs = [...document.querySelectorAll('img')];
  const de = document.documentElement;
  return {
    docH: de.scrollHeight,
    overflow: de.scrollWidth - de.clientWidth,
    cards: cards.length,
    fallbackNames: document.querySelectorAll('.nh-cover-fallback-name').length,
    monograms: document.querySelectorAll('.nh-cover-monogram').length,
    monogramTexts: [...document.querySelectorAll('.nh-cover-monogram')].map(e => txt(e)),
    maxChips: Math.max(...chipsPer),
    chipTotal: document.querySelectorAll('.nh-chip').length,
    extras: document.querySelectorAll('.nh-extra').length,
    descs: descs.length,
    descClipped: descs.filter(clipped).length,
    // 현행 CSS: ≤760px 에서는 .nh-tool-desc 가 2줄 클램프(206c 이후) — 클램프 규칙 밖의 의도치 않은 잘림만 센다
    descUnintended: descs.filter(el => clipped(el) && getComputedStyle(el).webkitLineClamp === 'none').length,
    titles: titles.length,
    titlesClipped: titles.filter(clipped).length,
    broken: imgs.filter(i => i.complete && i.naturalWidth === 0).length,
    unloaded: imgs.filter(i => !i.complete || i.naturalWidth === 0).length,
    theme: de.getAttribute('data-theme') || 'dark',
  };
}"""

GUIDES_JS = r"""() => {
  const txt = el => (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
  const cards = [...document.querySelectorAll('.guide-card')];
  const sums = [...document.querySelectorAll('.guide-card-summary')];
  const clamped = sums.filter(el => getComputedStyle(el).webkitLineClamp !== 'none'
      && getComputedStyle(el).webkitLineClamp !== 'initial'
      && el.scrollHeight > el.clientHeight + 2).length;
  const h1 = document.querySelector('h1');
  const firstCard = cards.find(c => c.getBoundingClientRect().height > 0);
  const imgs = [...document.querySelectorAll('img')];
  const de = document.documentElement;
  return {
    docH: de.scrollHeight,
    overflow: de.scrollWidth - de.clientWidth,
    cards: cards.length,
    groups: document.querySelectorAll('[data-guide-group]').length,
    groupTitles: [...document.querySelectorAll('.guide-group-head')].map(e => txt(e)),
    chips: [...document.querySelectorAll('[data-guide-filter]')].map(b => [b.getAttribute('data-guide-filter'), b.getAttribute('aria-pressed'), txt(b)]),
    sums: sums.length,
    sumEllipsis: sums.filter(el => txt(el).includes('…')).length,
    sumClamped: clamped,
    gameTags: document.querySelectorAll('.guide-game').length,
    goLabels: document.querySelectorAll('.guide-card .go').length,
    h1: h1 ? txt(h1) : '',
    h1Space: !!h1 && /\S\s+\S/.test(txt(h1)) && !/^(가이드|Guides|指南)\S/.test(txt(h1)),
    firstCardY: firstCard ? Math.round(firstCard.getBoundingClientRect().top + scrollY) : null,
    statsLinks: document.querySelectorAll('.guide-stats a').length,
    faqDetails: document.querySelectorAll('#faq details').length,
    broken: imgs.filter(i => i.complete && i.naturalWidth === 0).length,
    unloaded: imgs.filter(i => !i.complete || i.naturalWidth === 0).length,
    theme: de.getAttribute('data-theme') || 'dark',
  };
}"""

FILTER_JS = r"""() => {
  const vis = () => [...document.querySelectorAll('.guide-card')].filter(c => c.getBoundingClientRect().height > 0).length;
  const state = () => ({
    groups: [...document.querySelectorAll('[data-guide-group]')].map(g => [g.getAttribute('data-guide-group'), g.hidden]),
    pressed: [...document.querySelectorAll('[data-guide-filter]')].map(b => [b.getAttribute('data-guide-filter'), b.getAttribute('aria-pressed')]),
    visibleCards: vis(),
  });
  const all = state();
  document.querySelector('[data-guide-filter="gta-6"]').click();
  const gta = state();
  document.querySelector('[data-guide-filter="silver-palace"]').click();
  const silver = state();
  document.querySelector('[data-guide-filter="all"]').click();
  const back = state();
  return {all, gta, silver, back};
}"""

with sync_playwright() as p:
    browser = p.chromium.launch()
    for cfg, w, h, theme in (("m-light", 390, 844, "light"), ("m-dark", 390, 844, "dark"),
                             ("d-light", 1280, 800, "light"), ("d-dark", 1280, 800, "dark")):
        for name, path, js in (("home", "/ko/", HOME_JS), ("guides", "/ko/guides/", GUIDES_JS)):
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            page = ctx.new_page()
            errs: list[str] = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" and "ERR_FAILED" not in m.text else None)
            page.route("**/*", route)
            page.add_init_script(f"try{{localStorage.setItem('nexa:theme:v1', '{theme}');}}catch(e){{}}")
            page.goto(base + path, wait_until="load")
            page.wait_for_timeout(450)
            m = page.evaluate(js)
            tag = f"[{cfg}] {path}"
            check(f"{tag} 넘침 0 · 깨진 이미지 0 · JS 오류 0",
                  m["overflow"] == 0 and m["broken"] == 0 and m["unloaded"] == 0 and not errs,
                  f"ov={m['overflow']} broken={m['broken']} unloaded={m['unloaded']} errs={errs[:2]}")
            if name == "home":
                # 홈은 다크 고정(074-E), 가이드 목록은 테마 토글 반영
                check(f"{tag} 카드 14 · 대체 커버 이름 0 · 모노그램 0(104-B 제거)",
                      m["cards"] == 14 and m["fallbackNames"] == 0 and m["monograms"] == 0,
                      f"cards={m['cards']} fb={m['fallbackNames']} mono={m['monograms']}")
                check(f"{tag} 카드당 칩 ≤ 2 · 총 22 · '+N' 11",
                      m["maxChips"] <= 2 and m["chipTotal"] == 22 and m["extras"] == 11,
                      f"max={m['maxChips']} total={m['chipTotal']} extra={m['extras']}")
                check(f"{tag} 도구 6 · 설명 의도외 잘림 0 · 도구 제목 잘림 0",
                      m["descs"] == 6 and m["descUnintended"] == 0 and m["titles"] == 6 and m["titlesClipped"] == 0,
                      f"desc={m['descClipped']}/{m['descs']} unint={m['descUnintended']} title={m['titlesClipped']}/{m['titles']}")
                check(f"{tag} 홈 다크 고정 유지", m["theme"] == "dark", m["theme"])
            else:
                check(f"{tag} 테마 반영({theme})", m["theme"] == ("light" if theme == "light" else "dark"), m["theme"])
                check(f"{tag} 카드 28 · 그룹 7(실버·무한대·메이플·LoL·원신·GTA 6·비교)",
                      m["cards"] == 28 and m["groups"] == 7 and any("실버" in t for t in m["groupTitles"])
                      and any("GTA" in t for t in m["groupTitles"]), m["groupTitles"])
                check(f"{tag} 필터 칩 8(전체 선택)", len(m["chips"]) == 8
                      and m["chips"][0][0] == "all" and m["chips"][0][1] == "true"
                      and all(c[1] == "false" for c in m["chips"][1:]), m["chips"])
                check(f"{tag} 요약 28 · 클램프 0 · '…' 0", m["sums"] == 28 and m["sumClamped"] == 0 and m["sumEllipsis"] == 0,
                      f"sums={m['sums']} clamped={m['sumClamped']} ell={m['sumEllipsis']}")
                check(f"{tag} 게임 태그 0 · '읽기 →' 0", m["gameTags"] == 0 and m["goLabels"] == 0,
                      f"tags={m['gameTags']} go={m['goLabels']}")
                check(f"{tag} H1 두 span 공백 분리", m["h1Space"], m["h1"][:40])
                check(f"{tag} 첫 카드 y < 330", m["firstCardY"] is not None and m["firstCardY"] < 330, m["firstCardY"])
                check(f"{tag} .guide-stats 링크 9 · FAQ 3", m["statsLinks"] == 9 and m["faqDetails"] == 3,
                      f"links={m['statsLinks']} faq={m['faqDetails']}")
                if cfg == "m-light":
                    f = page.evaluate(FILTER_JS)
                    check(f"{tag} 필터: GTA 6 → 카드 1 · aria-pressed 전환",
                          f["gta"]["visibleCards"] == 1 and f["gta"]["pressed"][6] == ["gta-6", "true"]
                          and f["gta"]["pressed"][0] == ["all", "false"]
                          and [g[0] for g in f["gta"]["groups"] if not g[1]] == ["gta-6"], f["gta"])
                    check(f"{tag} 필터: 실버 팰리스 → 카드 18", f["silver"]["visibleCards"] == 18, f["silver"]["visibleCards"])
                    check(f"{tag} 필터: 전체 → 카드 28 복원", f["back"]["visibleCards"] == 28
                          and all(not g[1] for g in f["back"]["groups"]), f["back"]["visibleCards"])
                    page.screenshot(path=str(OUT / f"guides-{cfg}-filter-gta6.jpg"), type="jpeg", quality=70)
            page.screenshot(path=str(OUT / f"{name}-{cfg}.jpg"), full_page=True, type="jpeg", quality=65)
            ctx.close()

    # 다른 언어 — 390 라이트: 넘침 0 · 구조 동일
    for code, path in (("en", "/en/"), ("zh-hant", "/zh-hant/")):
        for name, tail, js in (("home", "", HOME_JS), ("guides", "guides/", GUIDES_JS)):
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.route("**/*", route)
            page.goto(base + path + tail, wait_until="load")
            page.wait_for_timeout(450)
            m = page.evaluate(js)
            tag = f"[390 {code}] {path + tail}"
            check(f"{tag} 넘침 0 · 오류 0", m["overflow"] == 0 and not errs, f"ov={m['overflow']} errs={errs[:1]}")
            if name == "home":
                check(f"{tag} 모노그램 0 · 칩 ≤ 2 · 설명 의도외 잘림 0",
                      m["monograms"] == 0 and m["fallbackNames"] == 0 and m["maxChips"] <= 2
                      and m["descUnintended"] == 0 and m["titlesClipped"] == 0,
                      f"mono={m['monograms']} max={m['maxChips']} dc={m['descClipped']} tc={m['titlesClipped']}")
            else:
                check(f"{tag} 카드 28 · 그룹 7 · '…' 0 · 클램프 0 · 첫 카드 y < 330",
                      m["cards"] == 28 and m["groups"] == 7 and m["sumEllipsis"] == 0 and m["sumClamped"] == 0
                      and m["firstCardY"] < 330 and m["chips"][0][0] == "all",
                      f"cards={m['cards']} groups={m['groups']} ell={m['sumEllipsis']} y={m['firstCardY']}")
            ctx.close()

    browser.close()

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
