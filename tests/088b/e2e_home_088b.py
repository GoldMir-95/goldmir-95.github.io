#!/usr/bin/env python3
"""088-B 홈 14카드 정렬 · ★ 44px · 맨 위로 비겹침 — Playwright e2e (로컬 dist, 외부 요청 차단).

/ko/ 홈을 360·390·768·1280·1440px(높이 844)로 열어 확인합니다.
- 게임 카드 14장: 열 수(2/2/3/4/4)와 각 줄 폭 합 + 간격 = 그리드 폭 → 마지막 줄 빈칸 0
- ★ 즐겨찾기: 카드 14장 전부 44×44 터치 영역, 보이는 사각형 ::before 30×30,
  누르면 aria-pressed·nexa:favs:v1 저장, 한 번 더 누르면 해제
- 맨 위로 버튼(44×44, 우하단 16/20): 480px 이상에서 등장, 스크롤 전 구간에서
  4번째 가이드 날짜·제목·태그와 겹침 면적 0
- 087-C 회귀 없음: 모노그램 14 · 카드당 칩 ≤ 2 · +N · 도구 설명 잘림 0
- 390 터치(coarse pointer) 문맥에서도 ★ 44×44 유지
- 스크린샷: --shots (기본 work/uxui-088b-shots/) 에 e2e-{폭}-*.png

실행: LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu python3 tests/088b/e2e_home_088b.py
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
ap.add_argument("--shots", default=str(ROOT.parent / "uxui-088b-shots"))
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


LAYOUT_JS = r"""() => {
  const round = (v) => Math.round(v * 10) / 10;
  const grid = document.querySelector('.nh-grid');
  const gr = grid.getBoundingClientRect();
  const gap = parseFloat(getComputedStyle(grid).columnGap) || 0;
  const cards = [...document.querySelectorAll('.nh-card')].filter(c => !c.hidden);
  const rows = {};
  cards.forEach(c => { const b = c.getBoundingClientRect(); const k = round(b.top + scrollY); (rows[k] = rows[k] || []).push(b); });
  const keys = Object.keys(rows).map(Number).sort((a, b) => a - b);
  const rowInfo = keys.map(k => {
    const r = rows[k];
    const sum = r.reduce((s, b) => s + b.width, 0) + gap * (r.length - 1);
    return { n: r.length, fillErr: round(sum - gr.width), rightGap: round(gr.right - Math.max(...r.map(b => b.right))), w: round(r[0].width) };
  });
  const favs = [...document.querySelectorAll('.nh-card .game-fav')];
  const favInfo = favs.map(f => {
    const b = f.getBoundingClientRect();
    const s = getComputedStyle(f, '::before');
    return { w: round(b.width), h: round(b.height), bw: s.width, bh: s.height, insetTop: s.top, insetLeft: s.left };
  });
  const clipped = (el) => el.scrollHeight > el.clientHeight + 2;
  const de = document.documentElement;
  return {
    vw: innerWidth, vh: innerHeight,
    overflow: de.scrollWidth - de.clientWidth,
    cards: cards.length,
    cols: rowInfo[0] ? rowInfo[0].n : 0,
    rows: rowInfo,
    favCount: favs.length,
    favInfo,
    monograms: document.querySelectorAll('.nh-cover-monogram').length,
    fallbackNames: document.querySelectorAll('.nh-cover-fallback-name').length,
    chipsMax: Math.max(...cards.map(c => c.querySelectorAll('.nh-chip').length)),
    extras: document.querySelectorAll('.nh-extra').length,
    toolDescClipped: [...document.querySelectorAll('.nh-tool-desc')].filter(clipped).length,
    toolTitleClipped: [...document.querySelectorAll('.nh-tool-title')].filter(clipped).length,
  };
}"""

BACKTOP_JS = r"""async () => {
  const frame = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  const inter = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) *
                          Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
  const bt = document.querySelector('[data-back-top]');
  const maxY = document.documentElement.scrollHeight - innerHeight;
  const jump = async (y) => { window.scrollTo({ top: y, behavior: 'instant' }); await frame(); };
  await jump(0);
  const hiddenTop = bt.hidden;
  await jump(470);
  const hidden470 = bt.hidden;
  await jump(500);
  const vis500 = !bt.hidden;
  const b = bt.getBoundingClientRect();
  const rect = { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
                 rightGap: Math.round(innerWidth - b.right), bottomGap: Math.round(innerHeight - b.bottom) };
  const dates = [...document.querySelectorAll('.nh-guide-date')];
  const titles = [...document.querySelectorAll('.nh-guide-title')];
  const tags = [...document.querySelectorAll('.nh-guide-tag')];
  const out = { hiddenTop, hidden470, vis500, rect,
                dateOverlap: [0, 0, 0, 0], titleOverlap: [0, 0, 0, 0], tagOverlap: [0, 0, 0, 0], worstY: null };
  for (let y = 480; y <= maxY; y += 8) {
    await jump(y);
    if (bt.hidden) continue;
    const br = bt.getBoundingClientRect();
    dates.forEach((d, i) => {
      out.dateOverlap[i] = Math.max(out.dateOverlap[i], Math.round(inter(br, d.getBoundingClientRect())));
      out.titleOverlap[i] = Math.max(out.titleOverlap[i], Math.round(inter(br, titles[i].getBoundingClientRect())));
      out.tagOverlap[i] = Math.max(out.tagOverlap[i], Math.round(inter(br, tags[i].getBoundingClientRect())));
    });
  }
  await jump(0);
  return out;
}"""

TOGGLE_JS = r"""(slug) => {
  const f = document.querySelector('[data-fav-toggle="' + slug + '"]');
  let ls = null;
  try { ls = JSON.parse(localStorage.getItem('nexa:favs:v1') || 'null'); } catch (e) { ls = 'ERR'; }
  return {
    pressed: f.getAttribute('aria-pressed'), isOn: f.classList.contains('is-on'),
    lsSlugs: Array.isArray(ls) ? ls.map(x => x.slug) : ls,
  };
}"""

EXPECT_COLS = {360: 2, 390: 2, 768: 3, 1280: 4, 1440: 4}

with sync_playwright() as p:
    browser = p.chromium.launch()

    for w in (360, 390, 768, 1280, 1440):
        print(f"\n=== {w}×844 /ko/ ===")
        ctx = browser.new_context(viewport={"width": w, "height": 844})
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.route("**/*", route)
        pg.goto(base + "/ko/", wait_until="load")
        pg.wait_for_timeout(450)

        d = pg.evaluate(LAYOUT_JS)
        check(f"[{w}] 가로 넘침 0", d["overflow"] == 0, d["overflow"])
        check(f"[{w}] JS 오류 0", len(errors) == 0, errors[:1])
        check(f"[{w}] 게임 카드 14장", d["cards"] == 14, d["cards"])
        check(f"[{w}] 열 수 {EXPECT_COLS[w]}", d["cols"] == EXPECT_COLS[w], d["cols"])
        fill_bad = [r for r in d["rows"] if abs(r["fillErr"]) > 1.6]
        check(f"[{w}] 모든 줄이 그리드 폭을 정확히 채움(빈칸 0)", len(fill_bad) == 0, fill_bad[:1])
        check(f"[{w}] 마지막 줄 오른쪽 끝 = 그리드 오른쪽 끝", abs(d["rows"][-1]["rightGap"]) <= 1.6, d["rows"][-1])
        exp_last_n = 14 % EXPECT_COLS[w] or EXPECT_COLS[w]
        check(f"[{w}] 마지막 줄 카드 {exp_last_n}개가 늘어나 채움", d["rows"][-1]["n"] == exp_last_n, d["rows"][-1])
        if EXPECT_COLS[w] == 4:
            check(f"[{w}] 4열 마지막 줄 두 카드가 반폭씩", d["rows"][-1]["n"] == 2 and d["rows"][-1]["w"] > d["rows"][0]["w"] * 1.8,
                  (d["rows"][-1]["w"], d["rows"][0]["w"]))
        if EXPECT_COLS[w] == 3:
            check(f"[{w}] 3열 마지막 줄 두 카드가 남은 폭을 나눔", d["rows"][-1]["n"] == 2 and d["rows"][-1]["w"] > d["rows"][0]["w"] * 1.4,
                  (d["rows"][-1]["w"], d["rows"][0]["w"]))

        # ★ 44×44 터치 영역 + ::before 30×30
        check(f"[{w}] ★ 버튼 14개", d["favCount"] == 14, d["favCount"])
        bad_size = [f for f in d["favInfo"] if abs(f["w"] - 44) > 0.6 or abs(f["h"] - 44) > 0.6]
        check(f"[{w}] ★ 터치 영역 44×44 (14개 전부)", len(bad_size) == 0, bad_size[:1])
        bad_vis = [f for f in d["favInfo"] if f["bw"] != "30px" or f["bh"] != "30px" or f["insetTop"] != "7px"]
        check(f"[{w}] ★ 보이는 사각형 ::before 30×30 · inset 7px", len(bad_vis) == 0, bad_vis[:1])

        # ★ 토글 — 누름 → 저장 → 해제
        s0 = pg.evaluate(TOGGLE_JS, "lol")
        check(f"[{w}] ★ 초기 꺼짐·저장 없음", s0["pressed"] == "false" and not s0["isOn"] and not s0["lsSlugs"], s0)
        pg.click('[data-fav-toggle="lol"]')
        pg.wait_for_timeout(300)
        s1 = pg.evaluate(TOGGLE_JS, "lol")
        check(f"[{w}] ★ 클릭 → aria-pressed=true·is-on·nexa:favs:v1 저장",
              s1["pressed"] == "true" and s1["isOn"] and s1["lsSlugs"] == ["lol"], s1)
        pg.click('[data-fav-toggle="lol"]')
        pg.wait_for_timeout(300)
        s2 = pg.evaluate(TOGGLE_JS, "lol")
        check(f"[{w}] ★ 다시 클릭 → 해제·저장 비움",
              s2["pressed"] == "false" and not s2["isOn"] and not s2["lsSlugs"], s2)

        # 087-C 회귀
        check(f"[{w}] 087-C 모노그램 14 · 옛 이름 0", d["monograms"] == 14 and d["fallbackNames"] == 0,
              (d["monograms"], d["fallbackNames"]))
        check(f"[{w}] 087-C 카드당 칩 ≤ 2 · +N 존재", d["chipsMax"] <= 2 and d["extras"] >= 1, (d["chipsMax"], d["extras"]))
        if w in (390, 1280):
            check(f"[{w}] 087-C 도구 설명·제목 잘림 0", d["toolDescClipped"] == 0 and d["toolTitleClipped"] == 0,
                  (d["toolDescClipped"], d["toolTitleClipped"]))

        # 스크린샷: 상단
        pg.screenshot(path=str(OUT / f"e2e-{w}-top.png"))
        pg.query_selector(".nh-card").screenshot(path=str(OUT / f"e2e-{w}-card1.png"))

        # 맨 위로 버튼 — 크기·위치·등장·4번째 가이드 비겹침
        bt = pg.evaluate(BACKTOP_JS)
        check(f"[{w}] 맨 위로: 상단 비표시 · 470 비표시 · 500 표시",
              bt["hiddenTop"] and bt["hidden470"] and bt["vis500"], bt)
        r = bt["rect"]
        check(f"[{w}] 맨 위로 44×44 · 우 16 · 아래 20", r["w"] == 44 and r["h"] == 44 and r["rightGap"] == 16 and r["bottomGap"] == 20, r)
        check(f"[{w}] 4번째 가이드 날짜 겹침 0 (전 스크롤 구간)", bt["dateOverlap"][3] == 0, bt["dateOverlap"])
        check(f"[{w}] 4번째 가이드 제목·태그 겹침 0", bt["titleOverlap"][3] == 0 and bt["tagOverlap"][3] == 0,
              (bt["titleOverlap"], bt["tagOverlap"]))

        # 스크린샷: 마지막 줄 · 가이드 끝(맨 위로 버튼이 4번째 가이드 옆에 선 순간)
        pg.evaluate("""() => { const c = document.querySelectorAll('.nh-card'); const r = c[c.length - 1].getBoundingClientRect(); window.scrollTo({ top: scrollY + r.top - 140, behavior: 'instant' }); }""")
        pg.wait_for_timeout(450)
        pg.screenshot(path=str(OUT / f"e2e-{w}-lastrow.png"))
        pg.evaluate("""() => { const g = document.querySelectorAll('.nh-guide'); const r = g[g.length - 1].getBoundingClientRect(); window.scrollTo({ top: scrollY + r.bottom - innerHeight + 8, behavior: 'instant' }); }""")
        pg.wait_for_timeout(450)
        pg.screenshot(path=str(OUT / f"e2e-{w}-guides-end.png"))
        ctx.close()

    # ---- 터치 문맥(390, coarse pointer): ★ 44×44 유지
    print("\n=== 390×844 touch(coarse) /ko/ ===")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    pg = ctx.new_page()
    pg.route("**/*", route)
    pg.goto(base + "/ko/", wait_until="load")
    pg.wait_for_timeout(450)
    d = pg.evaluate(LAYOUT_JS)
    bad_size = [f for f in d["favInfo"] if abs(f["w"] - 44) > 0.6 or abs(f["h"] - 44) > 0.6]
    bad_vis = [f for f in d["favInfo"] if f["bw"] != "30px" or f["bh"] != "30px"]
    check("[390 touch] ★ 44×44 · ::before 30×30 유지", len(bad_size) == 0 and len(bad_vis) == 0, (bad_size[:1], bad_vis[:1]))
    check("[390 touch] 가로 넘침 0 · 카드 14", d["overflow"] == 0 and d["cards"] == 14, (d["overflow"], d["cards"]))
    pg.tap('[data-fav-toggle="lol"]')
    pg.wait_for_timeout(300)
    s1 = pg.evaluate(TOGGLE_JS, "lol")
    check("[390 touch] 탭으로 ★ 토글", s1["pressed"] == "true" and s1["lsSlugs"] == ["lol"], s1)
    ctx.close()
    browser.close()

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
