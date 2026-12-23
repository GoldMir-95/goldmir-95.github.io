#!/usr/bin/env python3
"""088-C 공통 크롬 주입·ananta Android·홈 모바일 Drawer — Playwright e2e 검증.

사용:
  python3 tests/088c/e2e_chrome_088c.py --dist dist --shots ../uxui-088c-shots/e2e

확인 항목 (390×844 · 1280×800):
- /ko/, /ko/ananta/, /lol/, /ko/gta-6/ — 언어 전환기 열림·3링크 / 푸터 정책 5종 /
  /lol/ 검색 ?q= 링크 / ananta Android 포함 플랫폼 / 076e A안 로고 / 086-C 탭 0.
- 홈: 390 Drawer 열림·링크 클릭 시 닫힘, 1280 Drawer 숨김·핵심 메뉴 3개 유지.
- 독립 허브 14종: 언어 전환기·검색 링크·정책 5종·헤더 한 줄(넘침 없음).
"""
import argparse
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("--dist", default=str(ROOT / "dist"))
ap.add_argument("--shots", default=str(ROOT.parent / "uxui-088c-shots" / "e2e"))
ARGS = ap.parse_args()

DIST = Path(ARGS.dist)
SHOTS = Path(ARGS.shots)
SHOTS.mkdir(parents=True, exist_ok=True)

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


class H(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(DIST)))
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{port}"

EXTRA = ["arc-raiders", "calendar", "codes", "feed", "genshin", "lol", "maplestory",
         "my", "pokemon", "silver-palace", "starrail", "sts2", "tft", "wuwa"]
POLICY = ["guides", "about", "contact", "privacy", "terms"]

STATE_JS = r"""() => {
  const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden'; };
  const header = document.querySelector('header');
  const utils = document.querySelector('.nx-utils');
  const hb = header.getBoundingClientRect();
  const ub = utils ? utils.getBoundingClientRect() : null;
  const lang = document.querySelector('[data-nx-lang]');
  const langBtn = document.querySelector('[data-nx-lang-btn]');
  const search = document.querySelector('a.nx-search-btn');
  const footer = document.querySelector('footer');
  const footHrefs = footer ? [...footer.querySelectorAll('a')].map(a => a.getAttribute('href') || '') : [];
  const logoLight = document.querySelector('.nx-brand-logo--light');
  const logoDark = document.querySelector('.nx-brand-logo--dark');
  const games = document.querySelector('.nx-games');
  const toggle = document.querySelector('[data-nx-nav-toggle]');
  return {
    overflowX: Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth),
    headerUtilsOver: ub ? Math.round(ub.right - hb.right) : 0,
    langVisible: vis(langBtn),
    langLinks: lang ? [...lang.querySelectorAll('a')].map(a => [a.getAttribute('href'), a.getAttribute('hreflang')]) : [],
    searchVisible: vis(search),
    searchHref: search ? search.getAttribute('href') : null,
    searchLabel: search ? (search.getAttribute('aria-label') || search.getAttribute('title') || '') : null,
    footHrefs,
    logoVisible: vis(logoLight) || vis(logoDark),
    tabbar: document.querySelectorAll('.nx-tabbar').length,
    gamesDisplay: games ? getComputedStyle(games).display : null,
    toggleVisible: vis(toggle),
    nhNavVisible: vis(document.querySelector('.nh-nav-link')),
    nhNavCount: document.querySelectorAll('.nh-nav-link').length,
    cards: document.querySelectorAll('.nh-card').length,
    monograms: document.querySelectorAll('.nh-cover-monogram').length,
    anSpecs: [...document.querySelectorAll('.an-spec')].map(e => (e.innerText || '').replace(/\s+/g, ' ').trim()),
    g6Specs: document.querySelectorAll('.g6-spec').length,
    segTabs: document.querySelectorAll('[data-nx-tab]').length,
    quickLinks: document.querySelectorAll('.nx-games .nx-quick').length,
    b073: document.querySelectorAll('.b073-nav').length,
  };
}"""


def policy_ok(foot_hrefs, code="ko"):
    return all(any(f"/{code}/{p}/" in h for h in foot_hrefs) for p in POLICY)


def load(pg, path):
    pg.goto(BASE + path, wait_until="load")
    pg.wait_for_timeout(250)


with sync_playwright() as p:
    browser = p.chromium.launch()

    # ---------------------------------------------------------- 1. 핵심 4페이지 × 390/1280
    pages = [
        ("home-ko", "/ko/"),
        ("ananta-ko", "/ko/ananta/"),
        ("lol", "/lol/"),
        ("gta6-ko", "/ko/gta-6/"),
    ]
    for width, height in ((390, 844), (1280, 800)):
        for name, path in pages:
            ctx = browser.new_context(viewport={"width": width, "height": height})
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.route("**/*", lambda r: r.continue_()
                     if r.request.url.startswith(BASE) or r.request.url.startswith("data:") else r.abort())
            load(pg, path)
            st = pg.evaluate(STATE_JS)
            tag = f"{name}@{width}"
            check(f"{tag}: 가로 넘침 0 · JS 오류 0 · 076e A안 로고 노출",
                  st["overflowX"] == 0 and not errs and st["logoVisible"],
                  f"ovf={st['overflowX']} errs={errs[:2]} logo={st['logoVisible']}")
            check(f"{tag}: 언어 전환기 노출", st["langVisible"] and len(st["langLinks"]) == 3, str(st["langLinks"]))
            check(f"{tag}: 푸터 정책 링크 5종", policy_ok(st["footHrefs"]), str(st["footHrefs"])[:300])

            if name == "home-ko":
                if width == 390:
                    check(f"{tag}: 홈 모바일 — 토글 노출·드로어 닫힘·핵심 메뉴 숨김",
                          st["toggleVisible"] and st["gamesDisplay"] == "none" and not st["nhNavVisible"])
                    pg.click("[data-nx-nav-toggle]")
                    pg.wait_for_timeout(200)
                    opened = pg.evaluate("() => { const g=document.querySelector('.nx-games'); return {d:getComputedStyle(g).display, open:g.classList.contains('is-open'), r:Math.round(g.getBoundingClientRect().top)}; }")
                    check(f"{tag}: 토글 클릭으로 드로어 열림(flex) · 바로 위 항목·빠른 링크 포함",
                          opened["d"] == "flex" and opened["open"] and st["quickLinks"] >= 4,
                          str(opened))
                    pg.screenshot(path=str(SHOTS / f"{name}-{width}-drawer.jpg"), type="jpeg", quality=80)
                    # 링크 클릭 → 닫힘 (이동은 막고 클래스만 확인)
                    pg.evaluate("document.querySelector('.nx-games .nx-guides-link').addEventListener('click', e => e.preventDefault())")
                    pg.click(".nx-games .nx-guides-link")
                    pg.wait_for_timeout(150)
                    still = pg.evaluate("document.querySelector('.nx-games').classList.contains('is-open')")
                    check(f"{tag}: 드로어 안 링크 클릭 시 닫힘", still is False)
                    pg.click("[data-nx-nav-toggle]")
                else:
                    check(f"{tag}: 홈 데스크톱 — 드로어 숨김 · 토글 숨김 · 핵심 메뉴 3개 노출",
                          st["gamesDisplay"] == "none" and not st["toggleVisible"]
                          and st["nhNavVisible"] and st["nhNavCount"] == 3)
                check(f"{tag}: 홈 14카드 · 모노그램 14 유지(087-C)",
                      st["cards"] == 14 and st["monograms"] == 14, f"cards={st['cards']} mono={st['monograms']}")
            if name == "ananta-ko":
                plat = st["anSpecs"][1] if len(st["anSpecs"]) > 1 else ""
                check(f"{tag}: ananta 스펙 4칸 · 플랫폼에 PC·Steam·PS5·iOS·Android 전부",
                      len(st["anSpecs"]) == 4 and all(x in plat for x in ("PC", "Steam", "PS5", "iOS", "Android")),
                      plat)
                check(f"{tag}: 086-C 회귀 없음 — nx-tabbar 0 · 섹션 탭 6",
                      st["tabbar"] == 0 and st["segTabs"] == 6, f"tabbar={st['tabbar']} tabs={st['segTabs']}")
            if name == "lol":
                check(f"{tag}: /lol/ 검색 ?q= 링크 노출(/ko/?q=)",
                      st["searchVisible"] and st["searchHref"] == "/ko/?q=" and bool(st["searchLabel"]),
                      str((st["searchVisible"], st["searchHref"], st["searchLabel"])))
                check(f"{tag}: /lol/ 언어 링크 = /lol/·/en/·/zh-hant/",
                      st["langLinks"] == [["/lol/", "ko"], ["/en/", "en"], ["/zh-hant/", "zh-Hant"]],
                      str(st["langLinks"]))
                check(f"{tag}: 087-B 보존 — b073-nav 0", st["b073"] == 0)
                check(f"{tag}: 헤더 한 줄 넘침 없음", st["headerUtilsOver"] <= 0, str(st["headerUtilsOver"]))
            if name == "gta6-ko":
                check(f"{tag}: 084-A 회귀 없음 — nx-tabbar 0 · g6-spec 4칸",
                      st["tabbar"] == 0 and st["g6Specs"] == 4)

            # 언어 메뉴 열림 확인(대표로 lol·ko 홈)
            if name in ("lol", "ananta-ko"):
                pg.click("[data-nx-lang-btn]")
                pg.wait_for_timeout(120)
                menu = pg.evaluate("() => { const m=document.querySelector('[data-nx-lang-menu]'); return {hidden:m.hidden, expanded:document.querySelector('[data-nx-lang-btn]').getAttribute('aria-expanded'), items:m.querySelectorAll('a').length}; }")
                check(f"{tag}: 언어 메뉴 클릭 시 열림(3항목 · aria-expanded true)",
                      menu["hidden"] is False and menu["expanded"] == "true" and menu["items"] == 3, str(menu))
                pg.keyboard.press("Escape")
                pg.wait_for_timeout(80)
                if name == "lol":
                    # 키보드: ArrowDown 으로 열고 첫 항목 포커스
                    pg.focus("[data-nx-lang-btn]")
                    pg.keyboard.press("ArrowDown")
                    pg.wait_for_timeout(100)
                    kbd = pg.evaluate("() => ({hidden:document.querySelector('[data-nx-lang-menu]').hidden, focused:(document.activeElement && document.activeElement.getAttribute('href')) || ''})")
                    check(f"{tag}: 언어 메뉴 키보드 ArrowDown 열기·첫 항목 포커스",
                          kbd["hidden"] is False and kbd["focused"] == "/lol/", str(kbd))
                    pg.keyboard.press("Escape")

            pg.screenshot(path=str(SHOTS / f"{name}-{width}.jpg"), type="jpeg", quality=80)
            ctx.close()

    # ---------------------------------------------------------- 2. 독립 허브 14종 회귀 스캔
    bad = []
    for slug in EXTRA:
        for width, height in ((390, 844), (1280, 800)):
            ctx = browser.new_context(viewport={"width": width, "height": height})
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.route("**/*", lambda r: r.continue_()
                     if r.request.url.startswith(BASE) or r.request.url.startswith("data:") else r.abort())
            load(pg, f"/{slug}/")
            st = pg.evaluate(STATE_JS)
            problems = []
            if st["overflowX"] != 0:
                problems.append(f"ovf={st['overflowX']}")
            if errs:
                problems.append(f"err={errs[:1]}")
            if not st["langVisible"] or st["langLinks"] != [[f"/{slug}/", "ko"], ["/en/", "en"], ["/zh-hant/", "zh-Hant"]]:
                problems.append(f"lang={st['langLinks']}")
            if not st["searchVisible"] or st["searchHref"] != "/ko/?q=":
                problems.append(f"search={st['searchHref']}")
            if not policy_ok(st["footHrefs"]):
                problems.append("policy5")
            if not st["logoVisible"]:
                problems.append("logo")
            if width == 1280 and st["headerUtilsOver"] > 0:
                problems.append(f"utilsOver={st['headerUtilsOver']}")
            if st["b073"] != 0:
                problems.append("b073")
            if problems:
                bad.append((slug, width, problems))
            if slug == "lol":
                pg.screenshot(path=str(SHOTS / f"lol-{width}-hub.jpg"), type="jpeg", quality=80)
            ctx.close()
    check("독립 허브 14종 × 390/1280: 언어 전환기·검색 링크·정책 5종·로고·넘침 0·b073 0",
          not bad, str(bad[:4]))

    browser.close()

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
