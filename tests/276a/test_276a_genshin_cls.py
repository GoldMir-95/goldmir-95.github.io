#!/usr/bin/env python3
"""276-A: /genshin/ CLS 0.1026 → 0 · 3줄 최소 수리 가드 + Playwright 실측.

    TZ=UTC python3 scripts/build.py --clean
    python3 -m pytest tests/276a -q
    python3 tests/276a/test_276a_genshin_cls.py

검증 범위
  1) site/extra/genshin/index.html 인라인 CSS 의 .d71-dday 규칙 바로 뒤에 추가한 3줄
     (dday 최소 높이 · 타이머 최소 폭 · 데스크톱 전용 레일 빈 상태 예약)이 정확히 존재.
  2) 수리 3줄은 국소 수정: #rail-codes:empty 예약은 @media (min-width: 1041px) 안에만 있고,
     전역·모바일 규칙으로 새지 않는다.
  3) 기존 genshin 빈 섹션 숨김(258-B 델타: confEl/softEl/chkEl.hidden) 무회귀.
  4) site/static/js/nexa-shared-data.js sha256 불변.
  5) Playwright 로컬 dist 실측 — 1280×900 5회 + 390×844 3회, 각 회차 CLS <= 0.005(목표 0.0000),
     HTTP 200 · 가로 스크롤 0 · 콘솔/페이지 오류 0 · 빈 섹션 숨김 유지 · 초기 예약 크기 확인.
"""
from __future__ import annotations

import functools
import hashlib
import importlib.util
import re
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
GENSHIN = ROOT / "site/extra/genshin/index.html"
SHARED_JS = ROOT / "site/static/js/nexa-shared-data.js"
HAS_PLAYWRIGHT = importlib.util.find_spec("playwright") is not None

NEXA_SHARED_SHA = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"

# 276-A 3줄 수리(정확히 이 문자열)
DDAY_RULE_OLD = ".d71-dday { margin: 6px 0 0; font-size: 11.5px; font-weight: 800; color: var(--gold-2); }"
DDAY_RULE = ".d71-dday { margin: 6px 0 0; min-height: 1.65em; font-size: 11.5px; font-weight: 800; color: var(--gold-2); }"
TIMER_RULE = "#hero-phase-timer { display: inline-block; min-width: 66px; text-align: right; }"
RAIL_RULE = "@media (min-width: 1041px) { #rail-codes:empty { min-height: 475px; } }"

# (이름, 뷰포트, 반복 횟수)
VIEWPORTS = (
    ("1280", {"width": 1280, "height": 900}, 5),
    ("390", {"width": 390, "height": 844}, 3),
)
CLS_LIMIT = 0.005
SCREENSHOT = Path("/workspace/browser/276a-genshin-cls0-1280.png")

_LAST_PW: dict | None = None
_TAKE_SCREENSHOT = False


def _html() -> str:
    return GENSHIN.read_text(encoding="utf-8")


def _d71_style_block(html: str) -> str:
    blocks = re.findall(r"<style[^>]*>(.*?)</style>", html, re.S)
    hits = [b for b in blocks if ".d71-dday" in b]
    assert len(hits) == 1, f".d71-dday 인라인 스타일 블록이 정확히 1개가 아님: {len(hits)}"
    return hits[0]


# --------------------------------------------------------------------------- #
# 1) 정적 가드
# --------------------------------------------------------------------------- #
def test_cls_fix_three_lines_present():
    html = _html()
    block = _d71_style_block(html)
    # 구 규칙(예약 없는 .d71-dday)은 교체됐다
    assert DDAY_RULE_OLD not in html
    # 3줄 각각 정확히 1회, 인라인 스타일 블록 안에 존재
    for rule in (DDAY_RULE, TIMER_RULE, RAIL_RULE):
        assert html.count(rule) == 1, rule
        assert rule in block, rule
    assert "min-height: 1.65em;" in DDAY_RULE
    assert "display: inline-block; min-width: 66px; text-align: right;" in TIMER_RULE
    # 3줄은 .d71-dday 규칙 바로 뒤에 연속 배치(국소 수정)
    assert DDAY_RULE + "\n  " + TIMER_RULE + "\n  " + RAIL_RULE in block


def test_cls_fix_is_local_and_desktop_scoped():
    html = _html()
    block = _d71_style_block(html)
    # 레일 빈 상태 예약은 데스크톱(>=1041px) 전용 한 줄뿐 — 전역·모바일로 새지 않음
    assert html.count("#rail-codes:empty") == 1
    assert html.replace(RAIL_RULE, "").count("#rail-codes:empty") == 0
    assert html.count(RAIL_RULE) == 1
    # 타이머 규칙은 #hero-phase-timer 한 곳에만 추가(공용 .mono 등 미변경)
    assert block.count("hero-phase-timer {") == 1
    assert html.count(".d71-dday {") == 1
    # 기존 .d71-progress 규칙은 그대로
    assert ".d71-progress { height: 6px; margin: 8px 0 4px;" in block


def test_cls_fix_built_dist_matches():
    dist_html = DIST / "genshin/index.html"
    if not dist_html.is_file():
        pytest.skip("dist/genshin/index.html 없음 — TZ=UTC python3 scripts/build.py --clean 먼저 실행")
    html = dist_html.read_text(encoding="utf-8")
    for rule in (DDAY_RULE, TIMER_RULE, RAIL_RULE):
        assert rule in html, rule


def test_genshin_empty_section_guard_retained():
    html = _html()
    assert html.count("confEl.hidden = confEl.previousElementSibling.hidden = !g.confirmed.length;") == 1
    assert html.count("softEl.hidden = softEl.previousElementSibling.hidden = !g.soft.length;") == 1
    assert html.count("chkEl.hidden = chkEl.previousElementSibling.hidden = !g.checking.length;") == 1
    assert "해당 코드가 없습니다" not in html
    assert html.count("shortNote252") >= 3
    assert "[hidden] { display: none !important; }" in html


def test_nexa_shared_data_sha256_unchanged():
    assert hashlib.sha256(SHARED_JS.read_bytes()).hexdigest() == NEXA_SHARED_SHA


# --------------------------------------------------------------------------- #
# 2) Playwright 실측 (1280×900 5회 · 390×844 3회)
# --------------------------------------------------------------------------- #
class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _serve_dist():
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_QuietHandler, directory=str(DIST)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


def _dist_missing() -> str | None:
    for rel in ("genshin/index.html", "assets/css/nexa-chrome.css"):
        if not (DIST / rel).is_file():
            return f"dist/{rel} 없음 — TZ=UTC python3 scripts/build.py --clean 먼저 실행"
    return None


INIT_CLS = """
window.__ls = [];
try {
  new PerformanceObserver((l) => {
    for (const e of l.getEntries()) {
      if (e.hadRecentInput) continue;
      window.__ls.push({t: Math.round(e.startTime), value: e.value,
        sources: (e.sources || []).map(s => {
          const n = s.node; const el = n && (n.nodeType === 1 ? n : n.parentElement);
          return el ? (el.tagName.toLowerCase() + (el.id ? '#' + el.id : '')) : 'text';
        })});
    }
  }).observe({type: 'layout-shift', buffered: true});
} catch (e) {}
"""

MEASURE_JS = """() => {
  const rect = (sel) => { const el = document.querySelector(sel); if (!el) return null;
    const b = el.getBoundingClientRect(); return {w: Math.round(b.width * 10) / 10, h: Math.round(b.height * 10) / 10}; };
  const ls = window.__ls || [];
  const hiddenReport = {};
  for (const id of ['code-confirmed', 'code-soft', 'code-checking']) {
    const el = document.getElementById(id);
    if (!el) { hiddenReport[id] = {missing: true}; continue; }
    const prev = el.previousElementSibling;
    hiddenReport[id] = {hidden: el.hidden, display: getComputedStyle(el).display,
      kids: el.children.length, prevHidden: prev ? prev.hidden : null};
  }
  const timer = document.getElementById('hero-phase-timer');
  const dday = document.getElementById('phase-dday');
  const rail = document.getElementById('rail-codes');
  const railStyle = rail ? getComputedStyle(rail) : null;
  return {
    cls: Math.round(ls.reduce((a, x) => a + x.value, 0) * 10000) / 10000,
    shiftCount: ls.length,
    shifts: ls.map(x => ({t: x.t, value: Math.round(x.value * 100000) / 100000, sources: x.sources})),
    overflowX: Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
    timer: {rect: rect('#hero-phase-timer'), text: timer ? timer.textContent : null},
    dday: {rect: rect('#phase-dday'), text: dday ? dday.textContent : null},
    chip: rect('.gi-hero-side .nx-chip'),
    railCodes: {rect: rect('#rail-codes'), kids: rail ? rail.children.length : 0,
      minHeight: railStyle ? railStyle.minHeight : null},
    hiddenReport,
  };
}"""

RESERVE_JS = """() => {
  const out = {};
  const timer = document.getElementById('hero-phase-timer');
  const chip = timer ? timer.closest('.nx-chip') : null;
  if (timer) {
    const filledW = timer.getBoundingClientRect().width;
    const filledChip = chip ? chip.getBoundingClientRect().width : null;
    const text = timer.textContent;
    timer.textContent = '--:--:--';
    out.timerEmptyW = timer.getBoundingClientRect().width;
    out.timerEmptyChipW = chip ? chip.getBoundingClientRect().width : null;
    timer.textContent = text;
    out.timerFilledW = filledW;
    out.timerFilledChipW = filledChip;
  }
  const dday = document.getElementById('phase-dday');
  if (dday) {
    const filledH = dday.getBoundingClientRect().height;
    const text = dday.textContent;
    dday.textContent = '';
    out.ddayEmptyH = dday.getBoundingClientRect().height;
    dday.textContent = text;
    out.ddayFilledH = filledH;
  }
  return out;
}"""


def _playwright_checks(take_screenshot: bool = False) -> dict:
    from playwright.sync_api import sync_playwright

    server, base = _serve_dist()
    out: dict = {"runs": {}, "reserve": {}, "errors": []}
    errors: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for vpname, vp, n in VIEWPORTS:
                out["runs"][vpname] = []
                for i in range(n):
                    ctx = browser.new_context(viewport=vp, service_workers="block")
                    ctx.add_init_script(INIT_CLS)

                    def route(r):
                        if not r.request.url.startswith(base):
                            return r.abort()
                        return r.continue_()

                    ctx.route("**/*", route)
                    page = ctx.new_page()
                    tag = f"{vpname}#{i}"
                    page.on("pageerror", lambda e, tag=tag: errors.append(f"{tag}:pageerror:{e}"))
                    page.on("console", lambda m, tag=tag: errors.append(f"{tag}:console:{m.text}") if m.type == "error" else None)
                    resp = page.goto(f"{base}/genshin/", wait_until="load", timeout=30000)
                    page.wait_for_timeout(1500)
                    m = page.evaluate(MEASURE_JS)
                    m["status"] = resp.status if resp else None
                    m["run"] = i
                    if take_screenshot and vpname == "1280" and i == 0 and SCREENSHOT.parent.is_dir():
                        page.screenshot(path=str(SCREENSHOT), animations="disabled")
                        m["screenshot"] = str(SCREENSHOT)
                    if i == 0:
                        out["reserve"][vpname] = page.evaluate(RESERVE_JS)
                    out["runs"][vpname].append(m)
                    ctx.close()
            browser.close()
    finally:
        server.shutdown()
    out["errors"] = errors
    return out


def _assert_pw(d: dict) -> None:
    for vpname, vp, n in VIEWPORTS:
        runs = d["runs"][vpname]
        assert len(runs) == n, (vpname, len(runs))
        for m in runs:
            tag = f"genshin-{vpname}#{m['run']}"
            assert m["status"] == 200, (tag, m["status"])
            assert m["overflowX"] <= 1, (tag, m["overflowX"])
            assert m["cls"] <= CLS_LIMIT, (tag, m["cls"], m["shifts"][:3])
            # 기존 빈 섹션 숨김 유지: 내용 0개 ⇔ hidden, hidden 이면 display:none + 제목도 숨김
            for sec in ("code-confirmed", "code-soft", "code-checking"):
                r = m["hiddenReport"][sec]
                assert not r.get("missing"), (tag, sec)
                assert r["hidden"] == (r["kids"] == 0), (tag, sec, r)
                if r["hidden"]:
                    assert r["display"] == "none", (tag, sec, r)
                    assert r["prevHidden"] is True, (tag, sec, r)
            # 타이머·D-day·레일이 실제로 채워진 뒤 상태
            assert m["timer"]["text"] and m["timer"]["text"] != "--:--:--", (tag, m["timer"])
            assert m["dday"]["text"], (tag, m["dday"])
            assert m["timer"]["rect"]["w"] >= 66, (tag, m["timer"])
            assert m["railCodes"]["kids"] >= 1, (tag, m["railCodes"])
            if vpname == "1280":
                # 데스크톱 2컬럼 레일 카드 높이(코드 4개 = 475px)
                assert m["railCodes"]["rect"]["h"] >= 400, (tag, m["railCodes"])
        res = d["reserve"][vpname]
        # 초기 '--:--:--' 와 채워진 타이머의 폭이 같고(>=66px) 칩 폭도 그대로
        assert res["timerEmptyW"] >= 65.5, (vpname, res)
        assert abs(res["timerEmptyW"] - res["timerFilledW"]) <= 0.5, (vpname, res)
        assert abs(res["timerEmptyChipW"] - res["timerFilledChipW"]) <= 0.5, (vpname, res)
        # 빈 D-day 와 채워진 D-day 의 높이가 같고(약 18.97px = 1.65em) 미리 잡혀 있음
        assert res["ddayEmptyH"] >= 18.5, (vpname, res)
        assert abs(res["ddayEmptyH"] - res["ddayFilledH"]) <= 0.5, (vpname, res)
    assert not d["errors"], d["errors"][:5]


def test_playwright_genshin_cls_zero_1280x5_390x3():
    global _LAST_PW
    if not HAS_PLAYWRIGHT:
        pytest.skip("playwright 미설치")
    reason = _dist_missing()
    if reason:
        pytest.skip(reason)
    d = _playwright_checks(take_screenshot=_TAKE_SCREENSHOT)
    _LAST_PW = d
    _assert_pw(d)


def main() -> int:
    global _TAKE_SCREENSHOT
    _TAKE_SCREENSHOT = True
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    if _LAST_PW is not None:
        for vpname, vp, n in VIEWPORTS:
            for m in _LAST_PW["runs"][vpname]:
                print(f"PASS genshin-{vpname}#{m['run']}: status={m['status']} overflowX={m['overflowX']} "
                      f"cls={m['cls']} shifts={m['shiftCount']} timerW={m['timer']['rect']['w']} "
                      f"ddayH={m['dday']['rect']['h']} railH={m['railCodes']['rect']['h']}")
        shot = next((m.get("screenshot") for vpn, _, _ in VIEWPORTS for m in _LAST_PW["runs"][vpn] if m.get("screenshot")), None)
        if shot:
            print("screenshot:", shot)
        print("errors:", len(_LAST_PW["errors"]))
    print("276a OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
