#!/usr/bin/env python3
"""086-C ANANTA·DED.NET·팰월드 모바일 허브 대수술 — Playwright e2e (로컬 dist, 외부 요청 차단).

390×844 · 1280×800 × 라이트/다크:
- 가로 넘침 0 · 깨진 이미지 0 · JS(pageerror) 0
- ananta: nx-tabbar 0 · 섹션 탭 6개(390에서도 잘림 없음) · 스펙 4칸(4열/2열) ·
  카드 4장(2열/1열) · 확인 그리드 7개(2열/1열) · 설명 말줄임 해제 · 첫 화면에 카드 노출 ·
  상태 알약·KPI·strip-art·D-23 없음 · 탭 클릭 시 패널 전환(각 패널 넘침 0)
- dednet/palworld-mobile: nx-tabbar 0 · 스펙 4칸 · 상태 알약/중복 카드 없음 ·
  사실 표가 390에서 가로 스크롤 없이 카드형 · 첫 화면에 확인된 것 섹션 노출
- 포인트 색: ananta 파랑(#1d4ed8/#93c5fd), dednet 청록(#0e7490/#67e8f9),
  palworld-mobile 초록(#047857/#6ee7b7) — 크림슨(#c9184a) 아님
- 회귀: gta-6(084-A) 390 오버플로 0 · nx-tabbar 0 · 스펙 4칸
실행: LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu python3 tests/086c/e2e_hub_086c.py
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
ap.add_argument("--shots", default=str(ROOT.parent / "uxui-086c-shots" / "e2e"))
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


METRICS = r"""() => {
  const de = document.documentElement;
  const css = el => el ? getComputedStyle(el) : null;
  const cols = el => el ? css(el).gridTemplateColumns.split(' ').length : 0;
  const rect = el => el.getBoundingClientRect();
  const crumb = document.querySelector('.an-crumb, .breadcrumb');
  let crumbLine = 0;
  if (crumb) {
    const centers = [...crumb.children].map(e => { const r = rect(e); return r.top + r.height / 2; });
    crumbLine = Math.max(...centers) - Math.min(...centers);
  }
  const h1 = document.querySelector('h1');
  const tabsEl = document.querySelector('[data-nx-tabs]');
  const firstPanel = document.querySelector('.nx-panel:not([hidden])');
  const firstCard = firstPanel ? firstPanel.querySelector('.an-card, .nx-tile, .know-item, .nx-card') : null;
  const notHiddenCards = [...document.querySelectorAll('.nx-panel:not([hidden]) .an-card')];
  const firstSecHead = [...document.querySelectorAll('.section-head h2')][0];
  const wrap = document.querySelector('.table-wrap:has(.up-facts)');
  const pillSel = '.badge,.pill,.chip,.nx-tag,.an-badge,.state-chip';
  const pills = [...document.querySelectorAll(pillSel)].filter(e => e.offsetParent !== null && e.getBoundingClientRect().width > 0);
  return {
    theme: de.getAttribute('data-theme'),
    overflow: de.scrollWidth - de.clientWidth,
    broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length,
    tabbar: document.querySelectorAll('.nx-tabbar').length,
    tabs: document.querySelectorAll('[data-nx-tabs] [data-nx-tab]').length,
    tabsOver: tabsEl ? tabsEl.scrollWidth - tabsEl.clientWidth : 0,
    specs: document.querySelectorAll('.an-spec, .up-spec').length,
    specCols: cols(document.querySelector('.an-specs, .up-specs')),
    cards: document.querySelectorAll('.an-card').length,
    cardCols: cols(document.querySelector('.an-cards')),
    facts: document.querySelectorAll('.an-fact').length,
    factCols: cols(document.querySelector('.an-facts')),
    h1: h1 ? h1.innerText.trim().replace(/\s+/g, ' ') : '',
    h1H: h1 ? Math.round(rect(h1).height) : 0,
    crumbLine: Math.round(crumbLine * 10) / 10,
    ledeClamp: (() => { const l = document.querySelector('.an-lede, .up-lede'); return l ? css(l).webkitLineClamp : 'missing'; })(),
    firstCardY: firstCard ? Math.round(rect(firstCard).top) : null,
    firstSecY: firstSecHead ? Math.round(rect(firstSecHead).top) : null,
    tableOver: wrap ? wrap.scrollWidth - wrap.clientWidth : 0,
    tableW: wrap ? Math.round(rect(wrap).width) : 0,
    pills: pills.length,
    accent: css(document.body).getPropertyValue('--an-accent').trim() || css(document.body).getPropertyValue('--up-accent').trim(),
    text: document.body.innerText,
  };
}"""

ACCENTS = {
    "ananta": {"light": "#1d4ed8", "dark": "#93c5fd"},
    "dednet": {"light": "#0e7490", "dark": "#67e8f9"},
    "palworld-mobile": {"light": "#047857", "dark": "#6ee7b7"},
}
PAGES = [("ananta", "/ko/ananta/"), ("dednet", "/ko/dednet/"), ("palworld-mobile", "/ko/palworld-mobile/")]

with sync_playwright() as p:
    browser = p.chromium.launch()
    for slug, path in PAGES:
        for theme in ("light", "dark"):
            for width, height, tag in ((390, 844, "390x844"), (1280, 800, "1280x800")):
                ctx = browser.new_context(viewport={"width": width, "height": height})
                page = ctx.new_page()
                errors: list[str] = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.add_init_script(f"try{{localStorage.setItem('nexa:theme:v1','{theme}');}}catch(e){{}}")
                page.route("**/*", route)
                page.goto(base + path, wait_until="load")
                page.wait_for_timeout(450)
                key = f"{slug} {tag} {theme}"
                m = page.evaluate(METRICS)
                text = m.pop("text")
                check(f"{key} · 가로 넘침 0", m["overflow"] == 0, m["overflow"])
                check(f"{key} · 깨진 이미지 0", m["broken"] == 0, m["broken"])
                check(f"{key} · JS 오류 0", not errors, errors[:2])
                check(f"{key} · 상단 nx-tabbar 0", m["tabbar"] == 0, m["tabbar"])
                check(f"{key} · 포인트 색 {ACCENTS[slug][theme]}",
                      m["accent"].replace(" ", "").lower() == ACCENTS[slug][theme], m["accent"])
                check(f"{key} · 브레드크럼 수직 정렬(줄 어긋남 ≤ 2px)", m["crumbLine"] <= 2, m["crumbLine"])
                check(f"{key} · 스펙 4칸 ({'4열' if width > 760 else '2열'})",
                      m["specs"] == 4 and m["specCols"] == (4 if width > 760 else 2),
                      (m["specs"], m["specCols"]))
                check(f"{key} · 설명 말줄임 해제", m["ledeClamp"] in ("none", "unset"), m["ledeClamp"])

                if slug == "ananta":
                    check(f"{key} · 섹션 탭 6개 · 390에서도 잘림 없음",
                          m["tabs"] == 6 and m["tabsOver"] <= 0, (m["tabs"], m["tabsOver"]))
                    check(f"{key} · h1 = 무한대(ANANTA) 한 줄", m["h1"] == "무한대(ANANTA)" and m["h1H"] <= 48, (m["h1"], m["h1H"]))
                    check(f"{key} · 카드 4장 {'2열' if width > 640 else '1열'}",
                          m["cards"] == 4 and m["cardCols"] == (2 if width > 640 else 1), (m["cards"], m["cardCols"]))
                    check(f"{key} · 확인 그리드 7개 {'2열' if width > 640 else '1열'}",
                          m["facts"] == 7 and m["factCols"] == (2 if width > 640 else 1), (m["facts"], m["factCols"]))
                    check(f"{key} · 첫 화면에 첫 카드 노출(≤ 760)", m["firstCardY"] is not None and m["firstCardY"] <= 760, m["firstCardY"])
                    for banned in ("게임 상태", "데이터 상태", "사전 정보 제공", "D-23", "준비 중", "플랫폼 5"):
                        check(f"{key} · 중복·문제 문구 없음: {banned}", banned not in text)
                    # 탭 클릭 → 패널 전환 + 넘침 0
                    for tab in ("prep", "roster", "cities", "facts", "guides", "overview"):
                        page.click(f'[data-nx-tab="{tab}"]')
                        page.wait_for_timeout(140)
                        st = page.evaluate("""(t) => {
                          const sel = document.querySelector('[data-nx-tab][aria-selected="true"]')?.getAttribute('data-nx-tab');
                          const panel = document.querySelector('.nx-panel:not([hidden])');
                          const wrap = panel ? panel.querySelector('.nx-table-wrap') : null;
                          return {sel, panel: panel ? panel.getAttribute('data-nx-panel') : null,
                                  overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                                  tableOver: wrap ? wrap.scrollWidth - wrap.clientWidth : 0};
                        }""", tab)
                        check(f"{key} · 탭 {tab} 전환", st["sel"] == tab and st["panel"] == tab
                              and st["overflow"] == 0 and st["tableOver"] == 0, st)
                else:
                    check(f"{key} · h1 24px·부제 포함 3줄 이하(높이 ≤ 80)", m["h1H"] <= 80, m["h1H"])
                    check(f"{key} · 첫 화면에 '지금까지 확인된 것' 섹션 노출(≤ 844)",
                          m["firstSecY"] is not None and m["firstSecY"] <= 844, m["firstSecY"])
                    check(f"{key} · 상태 알약·중복 카드 없음",
                          all(x not in text for x in ("게임 상태", "데이터 상태", "사전 정보 제공")), "banned text")
                    if width <= 640:
                        check(f"{key} · 사실 표 카드형(가로 스크롤 0 · 폭 = 뷰포트)",
                              m["tableOver"] == 0 and m["tableW"] <= 366, (m["tableOver"], m["tableW"]))
                    check(f"{key} · 사실 표 행 수(data-label) 유지",
                          page.evaluate("document.querySelectorAll('.up-facts tbody tr').length") >= 3)

                if slug == "ananta" and theme == "light" and width == 390:
                    page.click('[data-nx-tab="overview"]')
                    page.wait_for_timeout(120)
                page.screenshot(path=str(OUT / f"{slug}-{tag}-{theme}.jpg"), type="jpeg", quality=80)
                if width == 390:
                    page.screenshot(path=str(OUT / f"{slug}-{tag}-{theme}-full.jpg"), type="jpeg", quality=68, full_page=True)
                ctx.close()

    # 회귀 — gta-6 (084-A)
    for width, height in ((390, 844), (1280, 800)):
        ctx = browser.new_context(viewport={"width": width, "height": height})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/*", route)
        page.goto(base + "/ko/gta-6/", wait_until="load")
        page.wait_for_timeout(400)
        g6 = page.evaluate("""() => ({
          overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          tabbar: document.querySelectorAll('.nx-tabbar').length,
          tabs: document.querySelectorAll('.g6-tabs [data-nx-tab]').length,
          specs: document.querySelectorAll('.g6-spec').length,
        })""")
        check(f"gta-6(084-A) {width} · 회귀 없음(넘침 0 · nx-tabbar 0 · 탭 5 · 스펙 4 · JS 0)",
              g6["overflow"] == 0 and g6["tabbar"] == 0 and g6["tabs"] == 5 and g6["specs"] == 4 and not errors,
              (g6, errors[:1]))
        ctx.close()
    browser.close()

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
