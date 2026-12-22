#!/usr/bin/env python3
"""085-B /calendar/ 필터벽·알약 대수술 — Playwright E2E (로컬 dist, 390×844 · 1280×800, light/dark).

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu \
      python3 tests/085b/e2e_calendar_085b.py [--dist dist]

검증 항목
- 390×844: 첫 일정 카드 y < 800 · 필터 1줄 가로 스크롤 · 도구바 압축 · 가로 넘침 0 · 깨진 이미지 0 · JS 오류 0
- 이벤트 카드 상단 배지 ≤ 2(게임·구분) · ttag--live/상단 .fresh 없음 · 확인·출처는 메타(ev-info)
- 12px 미만 글자 0 (390·1280, light·dark)
- 보존: nextActionMs 정렬 · 카드/레일 구글 캘린더 링크 · #of-dock 활성 인디케이터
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
  const evs = [...document.querySelectorAll('#upcoming .ev')];
  const firstEv = evs[0] || document.querySelector('#upcoming .day-group');
  const firstY = firstEv ? Math.round(firstEv.getBoundingClientRect().top + window.scrollY) : null;
  const cardBadges = evs.slice(0, 6).map(ev => ({
    topBadges: ev.querySelectorAll('.ev-top > .gtag, .ev-top > .ttag').length,
    freshInTop: ev.querySelectorAll('.ev-top > .fresh').length,
    liveBadge: ev.querySelectorAll('.ttag--live').length,
    info: ev.querySelectorAll('.ev-info .fresh, .ev-info .ev-src').length,
    state: ev.querySelectorAll('.ev-state').length
  }));
  let tiny = 0;
  const leaves = [...document.querySelectorAll('body *')].filter(el => el.children.length === 0 && vis(el));
  for (const el of leaves) {
    const t = txt(el);
    if (t.length < 2) continue;
    if (parseFloat(getComputedStyle(el).fontSize) < 12) tiny++;
  }
  const fl = document.getElementById('filter-list');
  const tools = document.querySelector('.cal-tools');
  const dock = document.getElementById('of-dock');
  const activeDock = dock ? dock.querySelector('a[aria-current="page"]') : null;
  const up = window.__NEXACAL__ ? window.__NEXACAL__.upcoming() : [];
  const gcal = [...document.querySelectorAll('#upcoming .ev-gcal')];
  const nextGcal = [...document.querySelectorAll('#next-list .next-gcal')];
  return {
    firstY,
    evCount: evs.length,
    cardBadges,
    tiny,
    overflowX: Math.round(document.documentElement.scrollWidth - document.documentElement.clientWidth),
    broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length,
    filter: fl ? { h: Math.round(fl.getBoundingClientRect().height), sw: fl.scrollWidth, cw: fl.clientWidth, ovx: getComputedStyle(fl).overflowX } : null,
    toolsH: tools ? Math.round(tools.getBoundingClientRect().height) : null,
    dockDisplay: dock ? getComputedStyle(dock).display : 'none',
    dockActive: activeDock ? activeDock.getAttribute('href') : '',
    sorted: up.every((e, i) => i === 0 || up[i - 1].nextActionMs <= e.nextActionMs),
    upN: up.length,
    gcalN: gcal.length,
    gcalTextOk: gcal.length > 0 && gcal.every(a => a.textContent.trim() === '캘린더 추가 +' && (a.getAttribute('aria-label') || '').startsWith('구글 캘린더에 추가 +')),
    nextGcalN: nextGcal.length,
    nextLiN: document.querySelectorAll('#next-list li').length
  };
}
"""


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

    configs = [
        ("390x844-light", 390, 844, "light"),
        ("390x844-dark", 390, 844, "dark"),
        ("1280x800-light", 1280, 800, "light"),
        ("1280x800-dark", 1280, 800, "dark"),
    ]
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for name, w, h, theme in configs:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                ctx.add_init_script(f"try{{localStorage.setItem('nexa:cal:theme','{theme}');}}catch(e){{}}")
                ctx.route("**/*", lambda r: r.continue_() if (r.request.url.startswith(base) or r.request.url.startswith("data:") or r.request.url.startswith("blob:")) else r.abort())
                page = ctx.new_page()
                errs: list[str] = []
                page.on("pageerror", lambda e: errs.append(str(e)[:160]))
                page.goto(base + "/calendar/", wait_until="load", timeout=30000)
                page.wait_for_selector("#upcoming .ev", timeout=10000)
                page.wait_for_timeout(400)
                m = page.evaluate(MEASURE_JS)

                check(f"[{name}] JS 오류 0", len(errs) == 0)
                check(f"[{name}] 가로 넘침 0 · 깨진 이미지 0", m["overflowX"] == 0 and m["broken"] == 0)
                if w <= 480:
                    check(f"[{name}] 첫 일정 y < 800 ({m['firstY']})", m["firstY"] is not None and m["firstY"] < 800)
                    check(f"[{name}] 필터 1줄 가로 스크롤 (h={m['filter']['h']}, {m['filter']['sw']}>{m['filter']['cw']}, ovx={m['filter']['ovx']})",
                          m["filter"] is not None and m["filter"]["h"] < 70 and m["filter"]["ovx"] == "auto"
                          and m["filter"]["sw"] > m["filter"]["cw"])
                    check(f"[{name}] 도구바 압축 높이 ≤ 165 ({m['toolsH']}, 이전 292)", m["toolsH"] is not None and m["toolsH"] <= 165)
                    check(f"[{name}] #of-dock 활성 탭 = /calendar/ (display={m['dockDisplay']})",
                          m["dockDisplay"] == "grid" and "/calendar/" in (m["dockActive"] or ""))
                else:
                    check(f"[{name}] 첫 일정 y < 900 ({m['firstY']})", m["firstY"] is not None and m["firstY"] < 900)
                    check(f"[{name}] 필터 1줄 (h={m['filter']['h']})", m["filter"] is not None and m["filter"]["h"] < 70)
                    check(f"[{name}] #of-dock 숨김", m["dockDisplay"] == "none")
                check(f"[{name}] 카드 상단 배지 정확히 2개 · ttag--live/상단 .fresh 없음 · 메타·상태 존재",
                      len(m["cardBadges"]) > 0
                      and all(b["topBadges"] == 2 and b["freshInTop"] == 0 and b["liveBadge"] == 0
                              and b["info"] >= 2 and b["state"] == 1 for b in m["cardBadges"]))
                check(f"[{name}] 12px 미만 글자 0 ({m['tiny']})", m["tiny"] == 0)
                check(f"[{name}] nextActionMs 정렬 유지 ({m['upN']}건)", m["upN"] > 0 and m["sorted"])
                check(f"[{name}] 카드 캘린더 추가 + 링크 ({m['gcalN']}/{m['evCount']}) · 레일 캘린더 + ({m['nextGcalN']})",
                      m["gcalTextOk"] and m["gcalN"] == m["evCount"] and m["nextGcalN"] == m["nextLiN"] and m["nextGcalN"] > 0)
                ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
