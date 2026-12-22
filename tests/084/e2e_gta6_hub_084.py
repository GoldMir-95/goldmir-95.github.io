#!/usr/bin/env python3
"""084-A GTA 6 허브 전면 정리 — Playwright e2e (로컬 dist, 외부 요청 차단).

390×844 · 1280×800 × 라이트/다크:
- 가로 오버플로 0 · 깨진 이미지 0 · JS(pageerror) 0
- 상단 준비 중 탭 없음 · 섹션 탭 5개 클릭 동작 · 4칸 스펙 그리드 · 카드 1열(모바일)
- 중복 정보(긴 슬로건·D+34·KPI·상태 칩·미확인 수집품) 미노출
실행: LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu python3 tests/084/e2e_gta6_hub_084.py
"""
from __future__ import annotations

import functools
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
OUT = ROOT / "docs/screenshots/task-084a-gta6"
OUT.mkdir(parents=True, exist_ok=True)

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


with sync_playwright() as p:
    browser = p.chromium.launch()
    for theme in ("light", "dark"):
        for width, height, tag in ((390, 844, "390x844"), (1280, 800, "1280x800")):
            ctx = browser.new_context(viewport={"width": width, "height": height})
            page = ctx.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.add_init_script(f"try{{localStorage.setItem('nexa:theme:v1','{theme}');}}catch(e){{}}")
            page.route("**/*", route)
            page.goto(base + "/ko/gta-6/", wait_until="load")
            page.wait_for_timeout(400)
            key = f"{tag}-{theme}"
            info = page.evaluate("""() => {
              const html = document.documentElement;
              const spec = document.querySelector('.g6-specs');
              const cards = document.querySelector('.g6-cards');
              const css = el => getComputedStyle(el);
              return {
                overflow: html.scrollWidth - html.clientWidth,
                broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length,
                tabbar: document.querySelectorAll('.nx-tabbar').length,
                tabs: [...document.querySelectorAll('.g6-tabs button')].length,
                specs: document.querySelectorAll('.g6-spec').length,
                specCols: css(spec).gridTemplateColumns.split(' ').length,
                cardCols: css(cards).gridTemplateColumns.split(' ').length,
                h1: document.querySelector('h1').innerText,
                crumbH: Math.round(document.querySelector('.g6-crumb').getBoundingClientRect().height),
                crumbLine: (() => {
                  const kids = [...document.querySelector('.g6-crumb').children].map(e => Math.round(e.getBoundingClientRect().top + e.getBoundingClientRect().height / 2));
                  return Math.max(...kids) - Math.min(...kids);
                })(),
                ledeClamp: css(document.querySelector('.g6-lede')).webkitLineClamp,
                text: document.body.innerText,
              };
            }""")
            check(f"{key} 오버플로 0", info["overflow"] == 0, info["overflow"])
            check(f"{key} 깨진 이미지 0", info["broken"] == 0, info["broken"])
            check(f"{key} JS 오류 0", not errors, errors[:2])
            check(f"{key} 상단 서브탭(준비 중) 없음 · 섹션 탭 5개",
                  info["tabbar"] == 0 and info["tabs"] == 5, info)
            check(f"{key} h1 = GTA 6", info["h1"] == "GTA 6", info["h1"])
            check(f"{key} 스펙 4칸 (데스크톱 4열·모바일 2열)",
                  info["specs"] == 4 and info["specCols"] == (4 if width > 760 else 2), info["specCols"])
            check(f"{key} 카드 {'1열' if width <= 640 else '2열'}",
                  info["cardCols"] == (1 if width <= 640 else 2), info["cardCols"])
            check(f"{key} 설명 말줄임 해제", info["ledeClamp"] in ("none", "unset"), info["ledeClamp"])
            check(f"{key} 브레드크럼 한 줄(줄바꿈 없음)", info["crumbLine"] <= 2 and info["crumbH"] <= 48,
                  (info["crumbLine"], info["crumbH"]))
            for banned in ("준비 중", "D+34", "미확인", "게임 상태", "데이터 상태", "사전 정보 제공",
                           "바이스시티, USA", "태양이 가장 밝은"):
                check(f"{key} 중복·문제 문구 없음: {banned}", banned not in info["text"])
            # 섹션 탭 클릭 → 패널 전환
            for tab in ("progress", "map", "facts", "guides", "overview"):
                page.click(f'[data-nx-tab="{tab}"]')
                page.wait_for_timeout(120)
                sel = page.evaluate("""() => ({
                  sel: document.querySelector('[data-nx-tab][aria-selected="true"]')?.getAttribute('data-nx-tab'),
                  shown: !!document.querySelector('.nx-panel:not([hidden])[data-nx-panel="' + document.querySelector('[data-nx-tab][aria-selected="true"]')?.getAttribute('data-nx-tab') + '"]'),
                  overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                })""")
                check(f"{key} 탭 {tab}", sel["sel"] == tab and sel["shown"] and sel["overflow"] == 0, sel)
            page.click('[data-nx-tab="overview"]')
            page.wait_for_timeout(150)
            page.screenshot(path=str(OUT / f"gta6-{key}-fold.jpg"), type="jpeg", quality=82)
            page.screenshot(path=str(OUT / f"gta6-{key}-full.jpg"), type="jpeg", quality=82, full_page=True)
            ctx.close()
    browser.close()

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
