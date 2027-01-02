#!/usr/bin/env python3
"""275-A: PR #460(261-B) 잔여 4허브(/genshin/·/starrail/·/wuwa/·/sts2/) segv2 선별 이식 검증.

    TZ=UTC python3 scripts/build.py --clean
    python3 -m pytest tests/275a -q
    python3 tests/275a/test_275a_segv2_4hubs.py

검증 범위
  1) 4허브에 tierq-259b-v2-controls.css 로드 + .nx2-segv2 컨테이너 적용(필터 행·정렬/보기·
     최근 본 캐릭터·프리셋·서브탭·캐릭터/티어/유형/코스트 필터·스타레일 파티 기준 세그먼트).
  2) CSS 7) 블록(261-B) 이식 — hidden 컨테이너 보존 규칙(.nx2-segv2[hidden]), 44px 항목 규격,
     공유 클래스는 허브/컨테이너로 스코프(다른 허브 누출 방지).
  3) 무회귀 — starrail·wuwa softBox.hidden(270-A) 1회 유지, genshin 빈 섹션 숨김(confEl.hidden,
     258-B 델타) 유지. #recent-strip 은 hidden 상태에서 display:none.
  4) Playwright 로컬 dist 실측(390×844 · 1280×900) — HTTP 200 · 가로 스크롤 0 · 콘솔/페이지 오류 0 ·
     CLS 무회귀(genshin 1280 기존 0.1026 이하 / 나머지 0.02 이하) · 칩·버튼 터치 타깃 44px ·
     모든 상단 탭 전환 시에도 동일.
  5) site/static/js/nexa-shared-data.js sha256 불변.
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
CSS = ROOT / "site/static/css/tierq-259b-v2-controls.css"
SHARED_JS = ROOT / "site/static/js/nexa-shared-data.js"

HUBS = ("genshin", "starrail", "sts2", "wuwa")
HAS_PLAYWRIGHT = importlib.util.find_spec("playwright") is not None

NEXA_SHARED_SHA = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"

# 허브별 segv2 컨테이너 최소 표식(이식된 클래스 조합)
EXPECTED_MARKERS = {
    "genshin": (
        'class="gi-frow nx2-segv2 nx2-segv2--wrap" id="filter-el"',
        'class="gi-frow nx2-segv2 nx2-segv2--wrap" id="filter-role"',
        'class="gi-frow nx2-segv2 nx2-segv2--wrap" id="filter-tier"',
        'class="gi-frow nx2-segv2 nx2-segv2--wrap" id="filter-rarity"',
        'class="gi-frow nx2-segv2 nx2-segv2--wrap" id="filter-wp" data-073d="wp"',
        'class="d66-sort nx2-segv2"',
        'class="d73-view nx2-segv2"',
        'class="d66-recent nx2-segv2 nx2-segv2--wrap" id="recent-strip" hidden',
        'class="gi-presets nx2-segv2 nx2-segv2--wrap" id="party-presets"',
        'data-sub-panel="panel-guide"',
        'data-sub-panel="panel-reactions"',
        'data-sub-panel="panel-codes"',
    ),
    "starrail": (
        'class="sr-frow nx2-segv2 nx2-segv2--wrap" id="filter-path"',
        'class="sr-frow nx2-segv2 nx2-segv2--wrap" id="filter-el"',
        'class="sr-frow nx2-segv2 nx2-segv2--wrap" id="filter-role"',
        'class="sr-frow nx2-segv2 nx2-segv2--wrap" id="filter-tier"',
        'class="sr-frow nx2-segv2 nx2-segv2--wrap" id="filter-rarity"',
        'class="d66-sort nx2-segv2"',
        'class="d73-view nx2-segv2"',
        'class="d66-recent nx2-segv2 nx2-segv2--wrap" id="recent-strip" hidden',
        'class="nx-seg nx2-segv2" id="party-mode-seg"',
        'class="sr-presets nx2-segv2 nx2-segv2--wrap" id="party-presets"',
        'data-sub-panel="panel-guide"',
        'data-sub-panel="panel-endgame"',
        'data-sub-panel="panel-codes"',
    ),
    "sts2": (
        'class="nx102b-subtabs nx2-segv2"',
        'class="st-chips nx2-segv2 nx2-segv2--wrap" id="char-chips"',
        'class="st-filters nx2-segv2" id="tier-filters"',
        'class="e65-types nx2-segv2 nx2-segv2--wrap" id="type-filters"',
        'class="e66-costs nx2-segv2 nx2-segv2--wrap" id="cost-filters"',
        'class="st-chips nx2-segv2 nx2-segv2--wrap" id="arch-chips"',
        'data-sub-panel="view-cards"',
        'data-sub-panel="view-guide"',
        'data-sub-panel="view-builds"',
        'data-sub-panel="view-patch"',
    ),
    "wuwa": (
        'class="wu-frow nx2-segv2 nx2-segv2--wrap" id="filter-el"',
        'class="wu-frow nx2-segv2 nx2-segv2--wrap" id="filter-role"',
        'class="wu-frow nx2-segv2 nx2-segv2--wrap" id="filter-tier"',
        'class="wu-frow nx2-segv2 nx2-segv2--wrap" id="filter-rarity"',
        'class="wu-frow nx2-segv2 nx2-segv2--wrap" id="filter-wp" data-073d="wp"',
        'class="d66-sort nx2-segv2"',
        'class="d73-view nx2-segv2"',
        'class="d66-recent nx2-segv2 nx2-segv2--wrap" id="recent-strip" hidden',
        'class="wu-presets nx2-segv2 nx2-segv2--wrap" id="party-presets"',
        'data-sub-panel="panel-guide"',
        'data-sub-panel="panel-tower"',
        'data-sub-panel="panel-routine"',
        'data-sub-panel="panel-codes"',
    ),
}

# 허브별 서브탭 컨테이너에 nx2-segv2 가 붙었는지(서브탭 수)
EXPECTED_SUBTABS = {"genshin": 3, "starrail": 3, "sts2": 4, "wuwa": 4}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _hub_html(slug: str) -> str:
    return _read(ROOT / f"site/extra/{slug}/index.html")


def _css_block7() -> str:
    marker = "7) 261-B Queue A"
    assert marker in _read(CSS), "261-B CSS 블록 누락"
    return _read(CSS).split(marker, 1)[1]


# --------------------------------------------------------------------------- #
# 1) 정적 가드
# --------------------------------------------------------------------------- #
def test_4hubs_load_v2_controls_css():
    for slug in HUBS:
        html = _hub_html(slug)
        tag = '<link rel="stylesheet" href="{{BASE}}/assets/css/tierq-259b-v2-controls.css?v={{BUILD_ID}}">'
        assert tag in html, slug
        assert html.index(tag) > html.index("nexa-203b-a11y.css"), slug
        assert html.count("tierq-259b-v2-controls.css") == 1, slug


def test_segv2_applied_markers_in_4hubs():
    for slug in HUBS:
        html = _hub_html(slug)
        for marker in EXPECTED_MARKERS[slug]:
            assert marker in html, (slug, marker)
        subtabs = html.count("data-sub-panel=")
        applied = sum(
            1 for line in html.splitlines()
            if "data-sub-panel=" in line
            and ("nx099b-subtabs nx2-segv2" in line or "nx102b-subtabs nx2-segv2" in line)
        )
        assert applied == EXPECTED_SUBTABS[slug], (slug, applied, subtabs)
        assert subtabs >= applied, (slug, applied, subtabs)
        # 이식 후에도 구 규격만 남은 서브탭이 없어야 한다
        assert '<div class="nx099b-subtabs" ' not in html, slug
        assert '<div class="nx102b-subtabs" ' not in html, slug


def test_css_block7_scoped_rules():
    block = _css_block7()
    # hidden 컨테이너(최근 본 캐릭터 등) 보존
    assert ".nx2-segv2[hidden] { display: none !important; }" in block
    # 44px 항목 규격
    assert "min-height: 44px; min-width: 44px" in block
    # 컨테이너 공유 클래스는 반드시 .nx2-segv2 로 스코프(다른 허브 누출 방지)
    shared = (".d66-sort", ".d73-view", ".d66-recent", ".gi-frow", ".sr-frow", ".wu-frow",
              ".nx099b-subtabs", ".nx102b-subtabs", ".st-chips", ".st-filters",
              ".e65-types", ".e66-costs", ".nx-seg")
    body = re.sub(r"/\*.*?\*/", "", block, flags=re.S)
    body = re.sub(r"@media[^{]*\{", "", body)
    for sel_list in re.findall(r"([^{}]+)\{", body):
        for sel in sel_list.split(","):
            sel = sel.strip()
            if not sel or sel.startswith(".nx2-segv2"):
                continue
            if any(tok in sel for tok in shared):
                assert ".nx2-segv2" in sel, sel
    # sts2 캐릭터 칩 CLS 예약 높이(390 이하 50px)
    assert ".st-chips.nx2-segv2 { min-height: 98px; }" in block
    assert ".st-chips.nx2-segv2 { flex-wrap: nowrap; overflow-x: auto; min-height: 50px; }" in block
    # 모바일 필터 행 1줄 가로 스크롤
    assert ".gi-frow.nx2-segv2, .sr-frow.nx2-segv2, .wu-frow.nx2-segv2" in block


def test_nonregression_softbox_hidden_and_genshin_empty_section():
    for slug in ("starrail", "wuwa"):
        html = _hub_html(slug)
        assert html.count("if (softBox) softBox.hidden = !g.soft.length;") == 1, slug
        assert "if (softLabel) softLabel.hidden = !g.soft.length;" in html, slug
        assert "[hidden] { display: none !important; }" in html, slug
        # segv2 가 softBox 렌더 블록을 건드리지 않았는지(renderCodes 원형 유지)
        assert "if (softBox) softBox.innerHTML = g.soft.map(" in html, slug
    genshin = _hub_html("genshin")
    assert "softEl.hidden = softEl.previousElementSibling.hidden = !g.soft.length;" in genshin
    assert "confEl.hidden = confEl.previousElementSibling.hidden = !g.confirmed.length;" in genshin
    assert "해당 코드가 없습니다" not in genshin
    assert genshin.count("shortNote252") >= 3
    # wuwa shortNote252 유지
    assert _hub_html("wuwa").count("shortNote252") >= 4


def test_nexa_shared_data_sha256_unchanged():
    assert hashlib.sha256(SHARED_JS.read_bytes()).hexdigest() == NEXA_SHARED_SHA


# --------------------------------------------------------------------------- #
# 2) Playwright 실측 (390×844 · 1280×900)
# --------------------------------------------------------------------------- #
class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _serve_dist():
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_QuietHandler, directory=str(DIST)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


def _dist_missing() -> str | None:
    for slug in HUBS:
        for rel in (f"{slug}/index.html", "assets/css/tierq-259b-v2-controls.css"):
            if not (DIST / rel).is_file():
                return f"dist/{rel} 없음 — TZ=UTC python3 scripts/build.py --clean 먼저 실행"
    return None


INIT_CLS = """
window.__cls = 0;
try {
  new PerformanceObserver((l) => {
    for (const e of l.getEntries()) { if (!e.hadRecentInput) window.__cls += e.value; }
  }).observe({type: 'layout-shift', buffered: true});
} catch (e) {}
"""

MEASURE_JS = """() => {
  const small = []; const standaloneSmall = [];
  let targets = 0;
  for (const seg of document.querySelectorAll('.nx2-segv2')) {
    if (!seg.getClientRects().length) continue;
    for (const el of seg.querySelectorAll(':scope > button, :scope > a, :scope > .nx2-segv2-item')) {
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      targets++;
      if (r.width < 43.5 || r.height < 43.5) small.push([(el.textContent||'').trim().slice(0,12), Math.round(r.width*10)/10, Math.round(r.height*10)/10]);
    }
  }
  const standSel = '.gi-btn,.sr-btn,.wu-btn,.sr-owned-toggle,.gi-owned-toggle,.wu-owned-toggle,.gi-pick,.sr-pick,.wu-pick,.gi-reset,.sr-reset,.wu-reset,.d73-chip,.d73-face,.e73-markonly,.e71-strong,.e66-coreall,#view-cards .e65-clear,.e69-sort select,.gi-search,.sr-search,.wu-search,#view-cards .e65-search input,.st-pick';
  for (const el of document.querySelectorAll(standSel)) {
    if (el.closest('.nx2-segv2')) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    if (r.width < 43.5 || r.height < 43.5) standaloneSmall.push([el.className.slice(0,24), Math.round(r.width*10)/10, Math.round(r.height*10)/10]);
  }
  const visSeg = Array.from(document.querySelectorAll('.nx2-segv2')).filter(s => s.getClientRects().length);
  const radii = Array.from(new Set(visSeg.map(s => getComputedStyle(s).borderRadius)));
  const displays = Array.from(new Set(visSeg.map(s => getComputedStyle(s).display)));
  const recent = document.getElementById('recent-strip');
  return {
    cls: Math.round((window.__cls || 0) * 10000) / 10000,
    overflowX: Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
    segsTotal: document.querySelectorAll('.nx2-segv2').length,
    segsVisible: visSeg.length,
    targets, small, standaloneSmall,
    radii, displays,
    cssLoaded: Array.from(document.styleSheets).some(s => (s.href || '').includes('tierq-259b-v2-controls.css')),
    recentHiddenDisplay: recent ? getComputedStyle(recent).display : null,
  };
}"""

SOFTBOX_JS = """() => {
  const box = document.getElementById('code-soft');
  const label = document.getElementById('code-soft-label');
  if (!box || !label) return {ok: false};
  const before = box.hidden;
  box.hidden = true;
  const hiddenDisplay = getComputedStyle(box).display;
  box.hidden = before;
  return {ok: true, before, hiddenDisplay};
}"""


def _playwright_checks() -> dict:
    from playwright.sync_api import sync_playwright

    server, base = _serve_dist()
    out: dict = {}
    errors: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for vpname, vp in (("390", {"width": 390, "height": 844}), ("1280", {"width": 1280, "height": 900})):
                for slug in HUBS:
                    ctx = browser.new_context(viewport=vp, service_workers="block")
                    ctx.add_init_script(INIT_CLS)

                    def route(r):
                        if not r.request.url.startswith(base):
                            return r.abort()
                        return r.continue_()

                    ctx.route("**/*", route)
                    page = ctx.new_page()
                    page.on("pageerror", lambda e, s=slug, v=vpname: errors.append(f"{s}-{v}:pageerror:{e}"))
                    page.on("console", lambda m, s=slug, v=vpname: errors.append(f"{s}-{v}:console:{m.text}") if m.type == "error" else None)
                    resp = page.goto(f"{base}/{slug}/", wait_until="load", timeout=30000)
                    page.wait_for_timeout(900)
                    m = page.evaluate(MEASURE_JS)
                    m["status"] = resp.status if resp else None
                    tabs = page.evaluate(
                        "() => Array.from(document.querySelectorAll('[role=\"tab\"]'))"
                        ".filter(b => b.getClientRects().length && !b.closest('.nx2-segv2'))"
                        ".map(b => ({id: b.id, label: (b.textContent || '').trim().slice(0, 12)}))")
                    tab_measures = []
                    for t in tabs:
                        if t["id"]:
                            page.evaluate("(id) => { const el = document.getElementById(id); if (el) el.click(); }", t["id"])
                            page.wait_for_timeout(180)
                        tm = page.evaluate(MEASURE_JS)
                        tab_measures.append({
                            "tab": t["label"], "targets": tm["targets"], "small": tm["small"],
                            "standaloneSmall": tm["standaloneSmall"], "overflowX": tm["overflowX"],
                        })
                    m["tabs"] = tab_measures
                    if slug in ("starrail", "wuwa") and vpname == "390":
                        m["softbox"] = page.evaluate(SOFTBOX_JS)
                    out[f"{slug}-{vpname}"] = m
                    ctx.close()
            browser.close()
    finally:
        server.shutdown()
    out["errors"] = errors
    return out


CLS_LIMIT = {"genshin": 0.12, "starrail": 0.05, "sts2": 0.05, "wuwa": 0.05}
MIN_VISIBLE_SEGS = {"genshin": 7, "starrail": 7, "sts2": 5, "wuwa": 7}


def test_playwright_4hubs_segv2_390_1280():
    if not HAS_PLAYWRIGHT:
        pytest.skip("playwright 미설치")
    reason = _dist_missing()
    if reason:
        pytest.skip(reason)

    d = _playwright_checks()

    for vpname in ("390", "1280"):
        for slug in HUBS:
            m = d[f"{slug}-{vpname}"]
            tag = f"{slug}-{vpname}"
            assert m["status"] == 200, tag
            assert m["cssLoaded"] is True, tag
            assert m["segsTotal"] >= MIN_VISIBLE_SEGS[slug], tag
            assert m["segsVisible"] >= 3, (tag, m["segsVisible"])
            assert m["overflowX"] <= 1, (tag, m["overflowX"])
            assert m["cls"] <= CLS_LIMIT[slug], (tag, m["cls"])
            assert not m["small"], (tag, m["small"][:5])
            assert not m["standaloneSmall"], (tag, m["standaloneSmall"][:5])
            assert m["targets"] >= 10, (tag, m["targets"])
            assert "10px" in m["radii"], (tag, m["radii"])
            assert m["displays"] == ["flex"], (tag, m["displays"])
            if slug in ("genshin", "starrail", "wuwa"):
                assert m["recentHiddenDisplay"] == "none", (tag, m["recentHiddenDisplay"])
            for tm in m["tabs"]:
                assert not tm["small"], (tag, tm["tab"], tm["small"][:5])
                assert not tm["standaloneSmall"], (tag, tm["tab"], tm["standaloneSmall"][:5])
                assert tm["overflowX"] <= 1, (tag, tm["tab"], tm["overflowX"])

    for slug in ("starrail", "wuwa"):
        sb = d[f"{slug}-390"].get("softbox") or {}
        assert sb.get("ok") is True, slug
        assert sb["before"] is False, (slug, sb)  # 현재 soft 코드 존재 → 노출 유지
        assert sb["hiddenDisplay"] == "none", (slug, sb)  # hidden 속성 시 비노출

    assert not d["errors"], d["errors"][:5]


def main() -> int:
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    if HAS_PLAYWRIGHT and not _dist_missing():
        d = _playwright_checks()
        for vpname in ("390", "1280"):
            for slug in HUBS:
                m = d[f"{slug}-{vpname}"]
                print(f"PASS {slug}-{vpname}: status={m['status']} overflowX={m['overflowX']} "
                      f"cls={m['cls']} targets={m['targets']} segs={m['segsVisible']}/{m['segsTotal']} "
                      f"small={len(m['small'])} tabs={len(m['tabs'])}")
        print("errors:", len(d["errors"]))
    print("275a OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
