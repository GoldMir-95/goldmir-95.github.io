#!/usr/bin/env python3
"""087-A /my/ 5탭·12px·중복 정리 — Playwright E2E (로컬 dist).

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu \\
      python3 tests/087a/e2e_my_087a.py [--dist dist]

검증
- /my/ 390×844(light/dark)·1280×800(light/dark)
  · pageerror 0 · 가로 넘침 0 · 깨진 이미지 0 · 잘림(trunc) 0 · 12px 미만 글자 0
  · pills ≤ 40 · 중복 텍스트 종 ≤ 12 · 문서 높이 before 대비 감소(5314→<5200 · 3267→<3200)
  · 390px 5탭: 모두 보이고 오른쪽 ≤ 390 · 내용 잘림 없음(scrollWidth ≤ clientWidth) · 높이 ≥ 44
  · 게임 추가 칩 14개(도구 codes·calendar 없음) · 라벨 14개·최대 12개 · fav-count 0 / 12
  · 비서 요약 #adv-ov-line 3줄 목록 · 상단 '내 게임 바로가기' · 빈 상태 한 줄
  · of-top 높이(빈 상태) ≤ 330(모바일) / ≤ 360(데스크톱)
- 탭 전환 5개(overview/tasks/roster/codes/advisor) · 각 탭 12px 미만 0 · 잘림 0
- 즐겨찾기 5 + 숙제 켬 상태: of-mygames 노출 · 탭 390 안에 유지 · 진행률 바/요약 정상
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
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return r.width >= 2 && r.height >= 2 && cs.display !== 'none' && cs.visibility !== 'hidden'
      && parseFloat(cs.opacity) !== 0 && r.right >= -5 && r.left <= window.innerWidth + 5;
  };
  const txt = (el) => (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
  const all = Array.from(document.querySelectorAll('body *')).filter(vis);
  const tiny = [], trunc = [];
  for (const el of all) {
    const cs = getComputedStyle(el);
    const t = txt(el);
    if (!el.children.length && t.length >= 1 && parseFloat(cs.fontSize) < 12) tiny.push([t.slice(0, 20), parseFloat(cs.fontSize)]);
    if (!t) continue;
    const clip = (cs.overflow === 'hidden' || cs.overflowX === 'hidden' || cs.textOverflow === 'ellipsis') && (el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0);
    const clamp = (cs.webkitLineClamp && cs.webkitLineClamp !== 'none' && parseInt(cs.webkitLineClamp) > 0 && el.scrollHeight > el.clientHeight + 2);
    if (clip || clamp) trunc.push(t.slice(0, 40));
  }
  const pillRe = /(pill|badge|chip|tag|eyebrow|kicker|status|count|counter|label|meta|dot|stamp|ribbon)/i;
  const pills = [];
  for (const el of all) {
    const cs = getComputedStyle(el);
    const cls = (typeof el.className === 'string' ? el.className : '');
    const br = parseFloat(cs.borderTopLeftRadius) || 0;
    const h = el.getBoundingClientRect().height;
    const isPill = (br >= 999 || (br >= h / 2 - 1 && h <= 44 && br >= 10)) && el.children.length <= 1;
    const isBadge = pillRe.test(cls) && el.children.length <= 1 && txt(el).length > 0 && txt(el).length < 40;
    if ((isPill || isBadge) && txt(el).length > 0 && txt(el).length <= 40) pills.push(txt(el));
  }
  const leaves = all.filter(el => el.children.length === 0 && txt(el).length >= 2 && txt(el).length <= 40);
  const groups = {};
  for (const el of leaves) { const t = txt(el); groups[t] = (groups[t] || 0) + 1; }
  const dups = Object.entries(groups).filter(([, n]) => n >= 2).map(([t, n]) => [t, n]).sort((a, b) => b[1] - a[1]);

  const tabs = Array.from(document.querySelectorAll('.nx-tab')).map(el => {
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return { t: txt(el), x: Math.round(r.x), right: Math.round(r.right), w: Math.round(r.width), h: Math.round(r.height),
             fs: parseFloat(cs.fontSize), cl: el.scrollWidth <= el.clientWidth + 1, vis: vis(el) };
  });
  const tabsBar = document.querySelector('.nx-tabs');
  const add = document.getElementById('fav-add');
  const addChips = add ? Array.from(add.querySelectorAll('.my-add')).map(b => b.getAttribute('data-fav-toggle')) : [];
  const adv = document.getElementById('adv-ov-line');
  const ofTop = document.getElementById('of-top');
  const mygames = document.querySelector('.of-mygames');
  return {
    docH: Math.round(document.documentElement.scrollHeight),
    overflowX: Math.round(document.documentElement.scrollWidth - document.documentElement.clientWidth),
    broken: Array.from(document.images).filter(i => i.complete && i.naturalWidth === 0).length,
    tinyCount: tiny.length, tiny: tiny.slice(0, 5),
    truncCount: trunc.length, trunc: trunc.slice(0, 5),
    pillCount: pills.length,
    dupCount: dups.length, dups: dups.slice(0, 6),
    tabs, tabsScroll: tabsBar ? Math.round(tabsBar.scrollWidth - tabsBar.clientWidth) : null,
    addChips, addHead: txt(document.getElementById('fav-add-head')),
    favCount: txt(document.getElementById('fav-count')),
    advLines: adv ? adv.querySelectorAll('li').length : 0,
    advText: adv ? txt(adv) : '',
    ofTitle: txt(document.getElementById('of-mygames-title')),
    mygamesVis: mygames ? vis(mygames) : false,
    ofTopH: ofTop ? Math.round(ofTop.getBoundingClientRect().height) : null,
    favEmpty: txt(document.getElementById('fav-empty')),
    recentEmpty: txt(document.getElementById('recent-empty')),
    summary: txt(document.getElementById('ov-task-summary')),
    taskbarsHidden: Array.from(document.querySelectorAll('.my-taskbars')).every(b => b.hidden),
    railPct: txt(document.getElementById('rail-pct')),
    h1: (() => { const e = document.querySelector('h1'); return e ? { vis: vis(e), fs: parseFloat(getComputedStyle(e).fontSize) } : null; })(),
    dock: (() => { const d = document.getElementById('of-dock'); return d ? getComputedStyle(d).display : null; })(),
  };
}
"""

FAVS5 = json.dumps([{"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"}, {"slug": "starrail"}, {"slug": "lol"}])
TASKS2 = json.dumps({"games": {"genshin": True, "silver-palace": True}, "userConfigured": True})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    args = ap.parse_args()
    dist = Path(args.dist).resolve()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(dist)))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    def new_ctx(browser, w, h, theme, extra_init=""):
        ctx = browser.new_context(viewport={"width": w, "height": h})
        ctx.add_init_script(f"try{{localStorage.setItem('nexa:my:theme','{theme}');{extra_init}}}catch(e){{}}")
        ctx.route("**/*", lambda r: r.continue_() if (r.request.url.startswith(base) or r.request.url.startswith("data:")) else r.abort())
        return ctx

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            # ---------- 1. 기본(즐겨찾기 0) 4구성 ----------
            for cname, w, h, theme in (("390x844-light", 390, 844, "light"), ("390x844-dark", 390, 844, "dark"),
                                       ("1280x800-light", 1280, 800, "light"), ("1280x800-dark", 1280, 800, "dark")):
                ctx = new_ctx(browser, w, h, theme)
                pg = ctx.new_page(); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
                pg.goto(base + "/my/", wait_until="load", timeout=30000)
                pg.wait_for_timeout(700)
                m = pg.evaluate(MEASURE_JS)
                mob = w <= 480
                tag = f"[{cname}]"
                check(f"{tag} pageerror 0 · overflowX 0 · broken 0", not errs and m["overflowX"] == 0 and m["broken"] == 0)
                check(f"{tag} 12px 미만 글자 0 ({m['tinyCount']}) {m['tiny']}", m["tinyCount"] == 0)
                check(f"{tag} 잘림 0 ({m['truncCount']}) {m['trunc']}", m["truncCount"] == 0)
                check(f"{tag} pills ≤ 40 ({m['pillCount']}) · 중복 종 ≤ 12 ({m['dupCount']}) {m['dups'][:2]}",
                      m["pillCount"] <= 40 and m["dupCount"] <= 12)
                check(f"{tag} 문서 높이 {m['docH']} (before 5314/3267 대비 감소)",
                      m["docH"] < (5200 if mob else 3200))
                check(f"{tag} 탭 5개 모두 보임 · 가로 스크롤 없음({m['tabsScroll']})",
                      len(m["tabs"]) == 5 and all(t["vis"] for t in m["tabs"]) and m["tabsScroll"] is not None and m["tabsScroll"] <= 0)
                if mob:
                    check(f"{tag} 390px 5탭 잘림 없음: 오른쪽 ≤ 390 ({max(t['right'] for t in m['tabs'])}) · 내용 잘림 0 · 높이 ≥ 44",
                          max(t["right"] for t in m["tabs"]) <= 390 and all(t["cl"] and t["h"] >= 44 for t in m["tabs"]))
                    check(f"{tag} 모바일 탭 12px 하한 ({[t['fs'] for t in m['tabs']]})", all(t["fs"] >= 12 for t in m["tabs"]))
                    check(f"{tag} H1 노출({m['h1']['vis']}, {m['h1']['fs']}px) · 하단 독 표시 {m['dock']}",
                          m["h1"]["vis"] and m["h1"]["fs"] >= 18 and m["dock"] == "grid")
                    check(f"{tag} of-top(빈 상태) ≤ 330 ({m['ofTopH']})", m["ofTopH"] is not None and m["ofTopH"] <= 330)
                else:
                    check(f"{tag} of-top(빈 상태) ≤ 360 ({m['ofTopH']}) · 하단 독 숨김", m["ofTopH"] is not None and m["ofTopH"] <= 360 and m["dock"] == "none")
                check(f"{tag} 게임 추가 칩 14개(도구 없음) {m['addChips']}",
                      len(m["addChips"]) == 14 and "codes" not in m["addChips"] and "calendar" not in m["addChips"]
                      and len(set(m["addChips"])) == 14)
                check(f"{tag} 라벨 '{m['addHead']}' · fav-count '{m['favCount']}'",
                      "(14개 · 최대 12개)" in m["addHead"] and m["favCount"] == "0 / 12")
                check(f"{tag} 비서 요약 3줄 ({m['advLines']}): {m['advText'][:60]}",
                      m["advLines"] == 3 and "임박한 점검" in m["advText"] and "일일 초기화" in m["advText"])
                check(f"{tag} 상단 타이틀 '내 게임 바로가기' · 빈 상태 한 줄",
                      m["ofTitle"] == "내 게임 바로가기" and m["favEmpty"].startswith("즐겨찾기 없음") and m["recentEmpty"] == "최근 방문 기록 없음")
                check(f"{tag} 숙제 0: 진행률 바 숨김({m['taskbarsHidden']}) · 요약 '{m['summary']}' · rail '{m['railPct']}'",
                      m["taskbarsHidden"] and m["summary"] == "켠 숙제 없음" and m["railPct"] == "—")
                ctx.close()

            # ---------- 2. 탭 5개 전환 · 각 탭 12px 미만 0 ----------
            ctx = new_ctx(browser, 390, 844, "light")
            pg = ctx.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
            pg.goto(base + "/my/", wait_until="load"); pg.wait_for_timeout(600)
            for tab, panel in (("overview", "panel-overview"), ("tasks", "panel-tasks"), ("roster", "panel-roster"),
                               ("codes", "panel-codes"), ("advisor", "panel-advisor")):
                pg.click(f"#tab-{tab}"); pg.wait_for_timeout(200)
                ok = pg.evaluate("(id) => document.getElementById(id).hidden === false && document.getElementById('tab-' + id.replace('panel-', '')).getAttribute('aria-selected') === 'true'", panel)
                m = pg.evaluate(MEASURE_JS)
                check(f"[tab {tab}] 전환 · tiny 0({m['tinyCount']}) · trunc 0({m['truncCount']}) · overflowX 0",
                      ok and m["tinyCount"] == 0 and m["truncCount"] == 0 and m["overflowX"] == 0)
            check("[tab] pageerror 0", not errs)
            ctx.close()

            # ---------- 3. 즐겨찾기 5 + 숙제 2게임 ----------
            for cname, w, h in (("390x844", 390, 844), ("1280x800", 1280, 800)):
                ctx = new_ctx(browser, w, h, "light",
                              f"localStorage.setItem('nexa:favs:v1', {json.dumps(FAVS5)});localStorage.setItem('nexa:my:tasks:v1', {json.dumps(TASKS2)});")
                pg = ctx.new_page(); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
                pg.goto(base + "/my/", wait_until="load"); pg.wait_for_timeout(700)
                m = pg.evaluate(MEASURE_JS)
                tag = f"[favs5 {cname}]"
                check(f"{tag} of-mygames 노출 · 타이틀 '내 게임 바로가기'", m["mygamesVis"] and m["ofTitle"] == "내 게임 바로가기")
                check(f"{tag} tiny 0({m['tinyCount']}) · trunc 0({m['truncCount']}) · overflowX 0 · pageerror 0",
                      m["tinyCount"] == 0 and m["truncCount"] == 0 and m["overflowX"] == 0 and not errs)
                check(f"{tag} fav-count '5 / 12' · 추가 칩 14", m["favCount"] == "5 / 12" and len(m["addChips"]) == 14)
                check(f"{tag} 숙제 요약 '{m['summary']}' · 진행률 바 표시",
                      m["summary"].startswith("숙제 0/") and "완료" in m["summary"] and not m["taskbarsHidden"])
                if w <= 480:
                    check(f"[favs5 390] 5탭 여전히 잘림 없음 ({max(t['right'] for t in m['tabs'])}) · 내용 잘림 0",
                          max(t["right"] for t in m["tabs"]) <= 390 and all(t["cl"] for t in m["tabs"]))
                ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
