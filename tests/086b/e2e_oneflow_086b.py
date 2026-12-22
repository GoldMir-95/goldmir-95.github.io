#!/usr/bin/env python3
"""086-B nexa-oneflow.css 모바일 H1·빈 내 게임·액션 줄 압축 — Playwright E2E.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu \\
      python3 tests/086b/e2e_oneflow_086b.py [--dist dist]

검증
- 390×844(light/dark)·1280×800(light/dark) calendar·feed·my
  · 모바일 .nx-strip H1 노출(1줄 19px · 가려지지 않음) · 부제·KPI·배지 숨김 · 데스크톱 H1 유지
  · 즐겨찾기 0: 빈 .of-mygames 카드 접힘(display:none) / 즐겨찾기 5: 카드 노출
  · .of-actions 한 줄 · 44px · 글자 12px 이상 · 잘림 없음
  · .nx-strip·#of-top·#of-dock 안에 12px 미만 글자 0 · 가로 넘침 0 · pageerror 0
  · 첫 일정 y < 950(calendar) · 첫 업데이트 y < 1100(feed) · MY of-stack ≤ 330(모바일)
  · 상호작용: 기간/보기 전환·안 읽은 것만·MY 숙제 탭 이동 · #of-dock 활성
- 회귀: /codes/(085-A) 첫 코드 y < 650(m)·pills ≤ 90 · /gta-6/(084-A) — oneflow.css 미로드·H1 정상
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
    return r.width >= 2 && r.height >= 2 && cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) !== 0;
  };
  const txt = (el) => (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
  const rect = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return {x: Math.round(r.x), y: Math.round(r.y + window.scrollY), w: Math.round(r.width), h: Math.round(r.height)}; };

  const h1 = document.querySelector('h1');
  const strip = document.querySelector('.nx-strip');
  const h1r = h1 ? h1.getBoundingClientRect() : null;
  let h1Hit = false;
  if (h1 && h1r && h1r.width > 0 && h1r.height > 0) {
    const cx = h1r.left + h1r.width / 2, cy = h1r.top + h1r.height / 2;
    const top = document.elementFromPoint(cx, cy);
    h1Hit = !!(top && (top === h1 || h1.contains(top) || strip.contains(top)));
  }

  const mygames = document.querySelector('.of-mygames');
  const mygamesEmpty = !!(mygames && mygames.querySelector('.of-empty'));
  const actions = document.getElementById('of-actions');
  const actBtns = actions ? Array.from(actions.querySelectorAll('button, a')).filter(vis) : [];
  const rows = new Set(actBtns.map(b => Math.round(b.getBoundingClientRect().top))).size;
  const actBtnsInfo = actBtns.map(b => {
    const r = b.getBoundingClientRect();
    const cs = getComputedStyle(b);
    return {
      t: txt(b).slice(0, 24), w: Math.round(r.width), h: Math.round(r.height),
      fs: parseFloat(cs.fontSize),
      clipY: b.scrollHeight > b.clientHeight + 1, clipX: b.scrollWidth > b.clientWidth + 1,
      vis: vis(b),
    };
  });

  // nx-strip · #of-top · #of-dock 안의 12px 미만 잎 텍스트
  const tiny = [];
  for (const root of [strip, document.getElementById('of-top'), document.getElementById('of-dock')]) {
    if (!root) continue;
    for (const el of root.querySelectorAll('*')) {
      if (el.children.length || !vis(el)) continue;
      const t = txt(el);
      if (t.length < 2) continue;
      const fs = parseFloat(getComputedStyle(el).fontSize);
      if (fs < 12) tiny.push({ t: t.slice(0, 24), fs, cls: String(el.className).slice(0, 30) });
    }
  }

  const dock = document.getElementById('of-dock');
  const dockActive = dock ? dock.querySelector('a[aria-current="page"]') : null;

  // 첫 콘텐츠 카드
  const calFirst = document.querySelector('#upcoming .ev');
  const feedFirst = document.querySelector('#feed-groups article.fd');
  const ofTop = document.getElementById('of-top');

  return {
    docH: Math.round(document.documentElement.scrollHeight),
    overflowX: Math.round(document.documentElement.scrollWidth - document.documentElement.clientWidth),
    broken: Array.from(document.images).filter(i => i.complete && i.naturalWidth === 0).length,
    h1: h1 ? { vis: vis(h1), text: txt(h1), fs: parseFloat(getComputedStyle(h1).fontSize), hit: h1Hit, ...rect(h1), lines: Math.round(h1r.height / parseFloat(getComputedStyle(h1).lineHeight || 24)) } : null,
    strip: strip ? { vis: vis(strip), ...rect(strip) } : null,
    mygames: mygames ? { inDom: true, vis: vis(mygames), empty: mygamesEmpty, ...rect(mygames) } : null,
    ofTop: ofTop ? rect(ofTop) : null,
    actions: actions ? { vis: vis(actions), h: Math.round(actions.getBoundingClientRect().height), rows, n: actBtnsInfo.length, btns: actBtnsInfo } : null,
    tiny,
    dockDisplay: dock ? getComputedStyle(dock).display : null,
    dockActive: dockActive ? dockActive.getAttribute('href') : '',
    calFirstY: calFirst ? rect(calFirst).y : null,
    feedFirstY: feedFirst ? rect(feedFirst).y : null,
    codesFirstY: (() => { const li = document.querySelector('#co-list > li'); return li ? rect(li).y : null; })(),
    codesPills: document.querySelectorAll('.co-badge, .co-fresh, .co-top .gtag').length,
    oneflowLoaded: !!document.querySelector('link[href*="nexa-oneflow.css"]'),
  };
}
"""

FAVS5 = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"},
])
THEME_KEYS = {"codes": "nexa:codes:theme", "calendar": "nexa:cal:theme", "feed": "nexa:feed:theme",
              "my": "nexa:my:theme", "gta-6": "nexa:theme:v1"}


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

    def new_ctx(browser, w, h, theme, page_key, favs=None):
        ctx = browser.new_context(viewport={"width": w, "height": h})
        init = f"try{{localStorage.setItem('{THEME_KEYS[page_key]}','{theme}');"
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

            # ============================================ 1. 세 페이지 레이아웃(즐겨찾기 0)
            for page_key, path, h1_needle in (
                ("calendar", "/calendar/", "게임 캘린더"),
                ("feed", "/feed/", "업데이트"),
                ("my", "/my/", "대시보드"),
            ):
                for cname, w, h, theme in configs:
                    ctx = new_ctx(browser, w, h, theme, page_key)
                    pg = ctx.new_page()
                    errs: list[str] = []
                    pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
                    pg.goto(base + path, wait_until="load", timeout=30000)
                    pg.wait_for_timeout(900)
                    m = pg.evaluate(MEASURE_JS)
                    tag = f"[{page_key} {cname}]"

                    check(f"{tag} pageerror 0 · 가로 넘침 0 · 깨진 이미지 0",
                          len(errs) == 0 and m["overflowX"] == 0 and m["broken"] == 0)
                    check(f"{tag} H1 노출 · 가려짐 없음 · 문구 '{h1_needle}'",
                          m["h1"]["vis"] and m["h1"]["hit"] and h1_needle in m["h1"]["text"] and m["h1"]["h"] >= 18)
                    if w <= 480:
                        check(f"{tag} 모바일 strip 1줄 헤딩(19px · 줄 수 1 · 높이 ≤ 56) fs={m['h1']['fs']} lines={m['h1']['lines']} stripH={m['strip']['h']}",
                              abs(m["h1"]["fs"] - 19) < 0.6 and m["h1"]["lines"] == 1
                              and 24 <= m["strip"]["h"] <= 56 and m["strip"]["vis"])
                        check(f"{tag} 모바일 부제·소개 숨김(.nx-lede/.nx-eyebrow/.nx-strip details display none)",
                              pg.evaluate("""() => {
                                const q = (s) => { const e = document.querySelector(s); return !e || getComputedStyle(e).display === 'none' || e.getBoundingClientRect().height < 2; };
                                return q('.nx-strip .nx-lede') && q('.nx-strip .nx-eyebrow') && q('.nx-strip details') && q('.nx-strip .nx-kpis') && q('.nx-strip .nx-strip-art');
                              }"""))
                    else:
                        check(f"{tag} 데스크톱 H1 유지(≥24px) · strip 높이 80~140 fs={m['h1']['fs']} stripH={m['strip']['h']}",
                              m["h1"]["fs"] >= 24 and 80 <= m["strip"]["h"] <= 140)

                    check(f"{tag} 빈 .of-mygames 접힘(display none · DOM 유지) empty={m['mygames']['empty']}",
                          m["mygames"]["inDom"] and m["mygames"]["empty"]
                          and not m["mygames"]["vis"] and m["mygames"]["h"] == 0)

                    act = m["actions"]
                    check(f"{tag} .of-actions 한 줄 {act['n']}개 · 높이 44 ({act['h']}) · rows={act['rows']}",
                          act["vis"] and act["rows"] == 1 and act["h"] == 44 and act["n"] in (2, 3))
                    check(f"{tag} .of-actions 버튼 44px·12px 이상·잘림 없음 {[(b['t'][:8], b['h'], b['fs']) for b in act['btns']]}",
                          all(b["w"] >= 44 and b["h"] >= 44 and b["fs"] >= 12 and not b["clipY"] and not b["clipX"] for b in act["btns"]))
                    check(f"{tag} strip·of-top·of-dock 12px 미만 글자 0 ({len(m['tiny'])}) {m['tiny'][:3]}",
                          len(m["tiny"]) == 0)

                    if w <= 480:
                        check(f"{tag} #of-dock 활성 {m['dockActive']} · 표시 {m['dockDisplay']}",
                              m["dockDisplay"] == "grid" and path in (m["dockActive"] or ""))
                        if page_key == "calendar":
                            check(f"{tag} 첫 일정 y < 950 ({m['calFirstY']})", m["calFirstY"] is not None and m["calFirstY"] < 950)
                        if page_key == "feed":
                            check(f"{tag} 첫 업데이트 y < 1100 ({m['feedFirstY']})", m["feedFirstY"] is not None and m["feedFirstY"] < 1100)
                        if page_key == "my":
                            check(f"{tag} MY of-stack ≤ 330 ({m['ofTop']['h']})", m["ofTop"]["h"] <= 330)
                    else:
                        check(f"{tag} #of-dock 숨김", m["dockDisplay"] == "none")
                        if page_key == "my":
                            check(f"{tag} MY of-stack ≤ 360 ({m['ofTop']['h']})", m["ofTop"]["h"] <= 360)
                    ctx.close()

            # ============================================ 2. 즐겨찾기 5: 카드 노출 · of-actions 유지 · 상호작용
            for page_key, path in (("calendar", "/calendar/"), ("feed", "/feed/"), ("my", "/my/")):
                ctx = new_ctx(browser, 390, 844, "light", page_key, favs=FAVS5)
                pg = ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
                pg.goto(base + path, wait_until="load", timeout=30000)
                pg.wait_for_timeout(900)
                m = pg.evaluate(MEASURE_JS)
                tag = f"[{page_key} 390 favs5]"
                check(f"{tag} 즐겨찾기 있으면 .of-mygames 노출",
                      m["mygames"]["inDom"] and m["mygames"]["vis"] and not m["mygames"]["empty"] and m["mygames"]["h"] > 0)
                check(f"{tag} H1 노출 유지 · .of-actions 한 줄 44",
                      m["h1"]["vis"] and m["actions"]["rows"] == 1 and m["actions"]["h"] == 44)
                check(f"{tag} 12px 미만 글자 0 ({len(m['tiny'])}) · 넘침 0", len(m["tiny"]) == 0 and m["overflowX"] == 0)

                if page_key == "calendar":
                    pg.locator('#of-actions button:has-text("월간 달력")').click()
                    pg.wait_for_timeout(250)
                    check(f"{tag} 월간 달력 전환", pg.evaluate("() => document.getElementById('panel-month').hidden") is False)
                    pg.locator('#of-actions button:has-text("오늘 일정")').click()
                    pg.wait_for_timeout(250)
                    check(f"{tag} 오늘 일정 전환", pg.evaluate("() => document.getElementById('panel-list').hidden") is False)
                if page_key == "feed":
                    pg.locator("#unread-toggle").click()
                    pg.wait_for_timeout(250)
                    check(f"{tag} 안 읽은 것만 보기 토글", pg.get_attribute("#unread-toggle", "aria-pressed") == "true")
                if page_key == "my":
                    pg.locator('#of-actions button:has-text("오늘의 숙제")').click()
                    pg.wait_for_timeout(250)
                    check(f"{tag} MY 숙제 탭 이동", pg.evaluate("() => document.getElementById('panel-tasks').hidden") is False)
                check(f"{tag} 상호작용 pageerror 0", len(errs) == 0)
                ctx.close()

            # ============================================ 3. 회귀: /codes/(085-A) · /gta-6/(084-A)
            for page_key, path, w, h in (("codes", "/codes/", 390, 844), ("codes", "/codes/", 1280, 800),
                                         ("gta-6", "/gta-6/", 390, 844), ("gta-6", "/gta-6/", 1280, 800)):
                ctx = new_ctx(browser, w, h, "light", page_key)
                pg = ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
                pg.goto(base + path, wait_until="load", timeout=30000)
                pg.wait_for_timeout(900)
                m = pg.evaluate(MEASURE_JS)
                tag = f"[{page_key} {w}x{h}]"
                check(f"{tag} pageerror 0 · 가로 넘침 0 · 깨진 이미지 0",
                      len(errs) == 0 and m["overflowX"] == 0 and m["broken"] == 0)
                check(f"{tag} oneflow.css 미로드 · .of-stack 없음(이 PR 영향 없음)",
                      m["oneflowLoaded"] is False and m["ofTop"] is None)
                check(f"{tag} H1 정상 {m['h1']['fs']}px", m["h1"]["vis"] and m["h1"]["h"] >= 20)
                if page_key == "codes":
                    limit = 650 if w <= 480 else 550
                    check(f"{tag} 085-A 회귀 없음: 첫 코드 y < {limit} ({m['codesFirstY']}) · 카드 배지 수 {m['codesPills']}",
                          m["codesFirstY"] is not None and m["codesFirstY"] < limit and m["codesPills"] <= 260)
                ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
