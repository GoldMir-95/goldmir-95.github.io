#!/usr/bin/env python3
"""274-A: TFT m1aCopy 더블클릭 라벨 고착 수리 · /lol/ 한글명 맵 연결 · /pokemon/ 2027 신년 캠페인 카드.

    TZ=UTC python3 scripts/build.py --clean
    PATH=/workspace/tools/node/bin:$PATH python3 -m pytest tests/274a -q
    PATH=/workspace/tools/node/bin:$PATH python3 tests/274a/test_274a_fixes.py

검증 범위
  1) /tft/ m1aCopy — dataset.origLabel 최초 1회 저장 + 이전 타이머 clearTimeout + 1.8초 복원 소스 가드.
  2) /lol/ — tierq-269a-lol-names.js 가 tierq-251b-lol-summoner.js 보다 먼저 로드되고,
     window.TIERQ_LOL_NAMES 가 있으면 formatChampion()·formatQueue() 로 챔피언·큐를 한국어 표기.
     node 런타임: 맵 로드 시 한글 변환 / 미로드 시 기존 영문 원문·QUEUE_NAMES 폴백 100% 무회귀 /
     configured:false 기존 안내 그대로.
  3) /pokemon/ — k-ny2027 신년 캠페인 카드(앰파르·앰파르나이트·2,027 VP·우편함 / 기간 /
     공식 EN 897 URL / JA 23:59 JST 차이 / 한국어 공지 미게시 정직 표기).
     data/apps.json pokemon.updated(2026-12-15) 무수정.
  4) Playwright(로컬 dist) — /tft/ #dg-quick-copy 단일 클릭·200ms 간격 더블클릭 후 2초 라벨 복원 실측,
     /lol/ 페이지 한글명 맵 실제 로드·변환, /pokemon/ 390px 카드 노출·가로 넘침 0.
  5) nexa-shared-data.js sha256 불변.
"""
from __future__ import annotations

import functools
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TFT_HTML_PATH = ROOT / "site" / "extra" / "tft" / "index.html"
LOL_HTML_PATH = ROOT / "site" / "extra" / "lol" / "index.html"
POKEMON_HTML_PATH = ROOT / "site" / "extra" / "pokemon" / "index.html"
NAMES_JS = ROOT / "site" / "static" / "js" / "tierq-269a-lol-names.js"
SUMMONER_JS = ROOT / "site" / "static" / "js" / "tierq-251b-lol-summoner.js"
SHARED_JS = ROOT / "site" / "static" / "js" / "nexa-shared-data.js"
APPS_JSON = ROOT / "data" / "apps.json"
DIST = ROOT / "dist"

NODE = shutil.which("node")
HAS_PLAYWRIGHT = importlib.util.find_spec("playwright") is not None

NEXA_SHARED_SHA = "f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1"
NY_URL = "https://champions-news.pokemon-home.com/en/page/897.html"
CONFIGURED_FALSE_MSG = (
    '<p class="t251b-msg">Riot API 키 연결 준비 중이에요. 연결되면 소환사 레벨·랭크가 바로 표시됩니다.</p>'
)
FAKE_OUTPUT_TOKENS = ("NaN", "undefined", "Infinity")


# --------------------------------------------------------------------------- #
# 1) TFT m1aCopy 소스 가드
# --------------------------------------------------------------------------- #
def _tft_copy_block() -> str:
    html = TFT_HTML_PATH.read_text(encoding="utf-8")
    start = html.index("function m1aCopy(text, btn, doneLabel){")
    end = html.index("function m1aCopyFallback(", start)
    return html[start:end]


def test_tft_m1a_copy_source_fix():
    block = _tft_copy_block()
    # 최초 문구는 dataset.origLabel 에 1회만 저장 — 두 번째 클릭이 '복사됨'을 원문으로 캡처하지 않는다.
    assert "btn.dataset.origLabel===undefined" in block
    assert "btn.dataset.origLabel=btn.textContent" in block
    # 이전 복원 타이머 해제 + 1.8초 뒤 origLabel 복원
    assert "clearTimeout(btn._m1aCopyTimer)" in block
    assert "setTimeout(function(){" in block and "1800" in block
    assert "btn.textContent=btn.dataset.origLabel" in block
    # 기존 고착 원인(var old=btn.textContent) 제거 확인
    assert "var old=btn.textContent" not in block
    assert "btn.textContent=old" not in block


# --------------------------------------------------------------------------- #
# 2) /lol/ 한글명 맵 연결 — 소스 + node 런타임
# --------------------------------------------------------------------------- #
def test_lol_names_script_wiring_source():
    html = LOL_HTML_PATH.read_text(encoding="utf-8")
    names_tag = '<script src="{{BASE}}/assets/js/tierq-269a-lol-names.js?v={{BUILD_ID}}" defer></script>'
    summoner_tag = '<script src="{{BASE}}/assets/js/tierq-251b-lol-summoner.js?v={{BUILD_ID}}" defer></script>'
    assert names_tag in html, "tierq-269a-lol-names.js 스크립트 태그 누락"
    assert summoner_tag in html, "tierq-251b-lol-summoner.js 스크립트 태그 누락"
    assert html.index(names_tag) < html.index(summoner_tag), (
        "defer 스크립트는 문서 순서대로 실행된다 — 한글명 맵이 소환사 UI보다 먼저 와야 한다"
    )
    js = SUMMONER_JS.read_text(encoding="utf-8")
    for token in ("TIERQ_LOL_NAMES", "formatChampion", "formatQueue", "championLabel"):
        assert token in js, token
    assert 'typeof window !== "undefined" && window.TIERQ_LOL_NAMES' in js
    assert NAMES_JS.is_file()


NODE_WITH_MAP = r"""
global.window = {};
require(process.argv[1]);  // tierq-269a-lol-names.js
require(process.argv[2]);  // tierq-251b-lol-summoner.js
const h = window.__TIERQ250B__;
const rowAshe = h.matchRowHtml({champion:"Ashe", win:true, kills:7, deaths:2, assists:11, kda:9, queue_id:420, played_at:null, duration_min:46});
const rowYi = h.matchRowHtml({champion:"MasterYi", win:false, queue_id:450});
const rowRenata = h.matchRowHtml({champion:"Renata", win:true, queue_id:400});
const rowUnknown = h.matchRowHtml({champion:"NewChampion2027", win:true, queue_id:99999});
const sum = h.matchSummaryHtml({games:3, wins:2, losses:1, win_rate:0.67, avg_kda:8.07, main_champion:"Ashe"}, 3);
const configuredFalse = h.resultHtml({configured:false});
const configuredFalseSection = h.matchSectionHtml({configured:false, matches:[]});
const q = {
  q400: h.queueName(400), q420: h.queueName(420), q450: h.queueName(450),
  q1710: h.queueName(1710), q99999: h.queueName(99999), qNull: h.queueName(null), qNumBad: h.queueName(420.5)
};
console.log(JSON.stringify({rowAshe, rowYi, rowRenata, rowUnknown, sum, configuredFalse, configuredFalseSection, q}));
"""

NODE_WITHOUT_MAP = r"""
global.window = {};
require(process.argv[1]);  // tierq-251b only (no names map)
const h = window.__TIERQ250B__;
const rowAshe = h.matchRowHtml({champion:"Ashe", win:true, kills:0, deaths:0, assists:0, kda:0, queue_id:420});
const rowDrMundo = h.matchRowHtml({champion:"DrMundo", win:false, queue_id:400});
const sum = h.matchSummaryHtml({games:1, wins:1, losses:0, win_rate:1, avg_kda:9, main_champion:"MasterYi"}, 1);
const q = {q400: h.queueName(400), q420: h.queueName(420), q450: h.queueName(450), q1710: h.queueName(1710), q99999: h.queueName(99999)};
console.log(JSON.stringify({rowAshe, rowDrMundo, sum, q, configuredFalse: h.resultHtml({configured:false})}));
"""


def _run_node(script: str, *args: str) -> dict:
    res = subprocess.run([NODE, "-e", script, *args], capture_output=True, text=True, timeout=30,
                         env={"PATH": str(Path(NODE).parent) + ":/usr/bin:/bin", "TZ": "UTC"})
    assert res.returncode == 0, res.stderr[:800]
    return json.loads(res.stdout.strip().splitlines()[-1])


def test_lol_names_node_with_map():
    if not NODE:
        pytest.skip("node 없음")
    d = _run_node(NODE_WITH_MAP, str(NAMES_JS), str(SUMMONER_JS))
    # 챔피언 한국어 표기
    assert '<b class="t268a-mchamp">애쉬</b>' in d["rowAshe"]
    assert '<b class="t268a-mchamp">마스터 이</b>' in d["rowYi"]
    assert '<b class="t268a-mchamp">레나타 글라스크</b>' in d["rowRenata"]
    # 큐 한국어 표기(formatQueue) — 표준 ID
    assert "솔로 랭크" in d["rowAshe"] and "칼바람 나락" in d["rowYi"] and "일반 게임" in d["rowRenata"]
    assert "46분" in d["rowAshe"]
    # 모르는 챔피언·큐는 지어내지 않는다(원문 유지 · 큐 메타 없음)
    assert '<b class="t268a-mchamp">NewChampion2027</b>' in d["rowUnknown"]
    assert "t268a-mmeta" not in d["rowUnknown"] and "99999" not in d["rowUnknown"]
    # 요약 주력 챔피언도 한국어
    assert "주력 챔피언 <b>애쉬</b>" in d["sum"]
    # configured:false 기존 출력 무회귀
    assert d["configuredFalse"] == CONFIGURED_FALSE_MSG
    assert d["configuredFalseSection"] == ""
    # 큐 헬퍼
    q = d["q"]
    assert q["q400"] == "일반 게임" and q["q420"] == "솔로 랭크" and q["q450"] == "칼바람 나락"
    assert q["q1710"] == "아레나"
    assert q["q99999"] is None and q["qNull"] is None
    assert q["qNumBad"] == "솔로 랭크"  # 맵은 null → 기존 QUEUE_NAMES 폴백(Math.trunc) 그대로
    for key, val in d.items():
        if isinstance(val, str):
            for bad in FAKE_OUTPUT_TOKENS:
                assert bad not in val, (key, bad, val[:120])


def test_lol_names_node_fallback_without_map():
    if not NODE:
        pytest.skip("node 없음")
    d = _run_node(NODE_WITHOUT_MAP, str(SUMMONER_JS))
    # 맵이 없으면 기존 영문 원문 그대로
    assert '<b class="t268a-mchamp">Ashe</b>' in d["rowAshe"]
    assert '<b class="t268a-mchamp">DrMundo</b>' in d["rowDrMundo"]
    assert "주력 챔피언 <b>MasterYi</b>" in d["sum"]
    # 기존 QUEUE_NAMES 폴백 그대로(일반 (드래프트) 등)
    assert "솔로 랭크" in d["rowAshe"]
    assert "일반 (드래프트)" in d["rowDrMundo"]
    q = d["q"]
    assert q["q400"] == "일반 (드래프트)" and q["q420"] == "솔로 랭크" and q["q450"] == "칼바람 나락"
    assert q["q1710"] is None and q["q99999"] is None
    assert d["configuredFalse"] == CONFIGURED_FALSE_MSG
    assert "t268a" not in d["configuredFalse"]


# --------------------------------------------------------------------------- #
# 3) /pokemon/ k-ny2027 신년 캠페인 카드
# --------------------------------------------------------------------------- #
def _pokemon_card_block() -> str:
    html = POKEMON_HTML_PATH.read_text(encoding="utf-8")
    start = html.index('id="pk-ny2027"')
    end = html.index('id="pk-gift"', start)
    return html[start:end]


def test_pokemon_ny2027_card_source():
    html = POKEMON_HTML_PATH.read_text(encoding="utf-8")
    card = _pokemon_card_block()
    assert 'data-event-id="k-ny2027"' in card
    # 보상 3종 + 수령처
    for needle in ("앰파르", "앰파르나이트", "2,027 VP", "우편함"):
        assert needle in card, needle
    # 기간(EN 897 기준) — 2027-01-01 11:00 ~ 01-14 10:59 KST
    assert "2027-01-01 11:00" in card and "01-14 10:59" in card and "KST" in card
    # 정직 표기: JA 23:59 JST 차이 · 한국어 공지 미게시 · 한국 종료 시각 미확정
    assert "23:59 JST" in card
    assert "한국어 공지 미게시" in card
    assert "한국 종료 시각 미확정" in card
    # 공식 EN 공지 897 링크
    assert f'href="{NY_URL}"' in card
    assert "New Year's Campaign 2027! Mega Evolve Ampharos!" in card
    # 카드는 첫 화면(view-rank) 안, 활성 선물 마감 카드보다 위 — view-type 섹션 전
    start = html.index('id="pk-ny2027"')
    assert html.index('<section class="view" id="view-rank"') < start < html.index('id="view-type"')
    # 허브 updated 는 스냅샷 갱신이 아니므로 임의 인상 금지
    apps = json.loads(APPS_JSON.read_text(encoding="utf-8"))["apps"]
    assert apps["pokemon"]["updated"] == "2026-12-15"


# --------------------------------------------------------------------------- #
# 4) Playwright 실측 — TFT 더블클릭 라벨 복원 · LoL 페이지 로드 · Pokemon 390 카드
# --------------------------------------------------------------------------- #
class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:  # noqa: A002
        pass


def _serve_dist():
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_QuietHandler, directory=str(DIST)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


def _dist_missing() -> str | None:
    for rel in ("tft/index.html", "lol/index.html", "pokemon/index.html",
                "assets/js/tierq-269a-lol-names.js", "assets/js/tierq-251b-lol-summoner.js"):
        if not (DIST / rel).is_file():
            return f"dist/{rel} 없음 — TZ=UTC python3 scripts/build.py --clean 먼저 실행"
    return None


def _block_external(ctx, base: str) -> None:
    def route(r):
        if not r.request.url.startswith(base):
            return r.abort()
        return r.continue_()
    ctx.route("**/*", route)


def _playwright_checks() -> dict:
    from playwright.sync_api import sync_playwright

    server, base = _serve_dist()
    out: dict = {}
    errors: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            # ---------------- TFT: m1aCopy 단일 클릭 · 더블클릭 ----------------
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
            _block_external(ctx, base)
            try:
                ctx.grant_permissions(["clipboard-read", "clipboard-write"])
            except Exception:
                pass
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(f"tft:{e}"))
            page.goto(f"{base}/tft/", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_function("typeof window.openDeck === 'function'", timeout=12000)
            page.evaluate("window.openDeck('ashe')")
            page.wait_for_selector("#dg-quick-copy", state="visible", timeout=8000)
            btn = page.locator("#dg-quick-copy")
            out["tft_initial"] = (btn.text_content() or "").strip()

            # 단일 클릭 → '복사됨' → 2초 뒤 원래 문구 복원
            btn.click()
            page.wait_for_function(
                "document.getElementById('dg-quick-copy').textContent === '복사됨'", timeout=1800)
            out["tft_single_after_click"] = (btn.text_content() or "").strip()
            page.wait_for_timeout(2000)
            out["tft_single_after_2s"] = (btn.text_content() or "").strip()

            # 200ms 간격 더블클릭 → 2초 뒤에도 원래 문구 복원(고착 없음)
            btn.click()
            page.wait_for_timeout(200)
            btn.click()
            page.wait_for_function(
                "document.getElementById('dg-quick-copy').textContent === '복사됨'", timeout=1800)
            out["tft_double_mid"] = (btn.text_content() or "").strip()
            page.wait_for_timeout(2000)
            out["tft_double_after_2s"] = (btn.text_content() or "").strip()
            ctx.close()

            # ---------------- LoL: 한글명 맵 실제 로드·변환 ----------------
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
            _block_external(ctx2, base)
            page2 = ctx2.new_page()
            page2.on("pageerror", lambda e: errors.append(f"lol:{e}"))
            page2.goto(f"{base}/lol/", wait_until="domcontentloaded", timeout=30000)
            page2.wait_for_function("!!(window.TIERQ_LOL_NAMES && window.__TIERQ250B__)", timeout=12000)
            out["lol_scripts"] = page2.evaluate(
                "Array.from(document.scripts).map(s => s.getAttribute('src')).filter(Boolean)"
                ".map(s => s.split('/').pop().split('?')[0])")
            out["lol_page"] = page2.evaluate(
                """() => ({
                  ashe: window.TIERQ_LOL_NAMES.formatChampion('Ashe'),
                  yi: window.TIERQ_LOL_NAMES.formatChampion('MasterYi'),
                  q420: window.TIERQ_LOL_NAMES.formatQueue(420),
                  q450: window.TIERQ_LOL_NAMES.formatQueue(450),
                  row: window.__TIERQ250B__.matchRowHtml({champion:'Ashe', win:true, kills:7, deaths:2,
                    assists:11, kda:9, queue_id:420, played_at:null, duration_min:46}),
                  queueName400: window.__TIERQ250B__.queueName(400)
                })""")
            ctx2.close()

            # ---------------- Pokemon: 390px 카드 노출 ----------------
            ctx3 = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
            _block_external(ctx3, base)
            page3 = ctx3.new_page()
            page3.on("pageerror", lambda e: errors.append(f"pokemon:{e}"))
            page3.goto(f"{base}/pokemon/", wait_until="domcontentloaded", timeout=30000)
            page3.wait_for_selector("#pk-ny2027", state="visible", timeout=10000)
            page3.wait_for_timeout(400)
            out["pokemon"] = page3.evaluate(
                """() => {
                  const c = document.getElementById('pk-ny2027');
                  const r = c.getBoundingClientRect();
                  const a = c.querySelector('a[href]');
                  return {
                    visible: r.width > 0 && r.height > 0,
                    width: Math.round(r.width), height: Math.round(r.height),
                    right: Math.round(r.right), innerWidth: window.innerWidth,
                    overflowX: Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
                    text: (c.textContent || '').replace(/\\s+/g, ' ').trim(),
                    href: a ? a.getAttribute('href') : null
                  };
                }""")
            ctx3.close()
            browser.close()
    finally:
        server.shutdown()
    out["errors"] = errors
    return out


def test_playwright_tft_lol_pokemon():
    if not NODE:
        pytest.skip("node 없음")
    if not HAS_PLAYWRIGHT:
        pytest.skip("playwright 미설치")
    reason = _dist_missing()
    if reason:
        pytest.skip(reason)

    d = _playwright_checks()

    # (a) TFT m1aCopy: 단일 클릭·더블클릭 모두 2초 뒤 '한줄 복사' 복원
    assert d["tft_initial"] == "한줄 복사", d["tft_initial"]
    assert d["tft_single_after_click"] == "복사됨", d["tft_single_after_click"]
    assert d["tft_single_after_2s"] == "한줄 복사", d["tft_single_after_2s"]
    assert d["tft_double_mid"] == "복사됨", d["tft_double_mid"]
    assert d["tft_double_after_2s"] == "한줄 복사", (
        f"더블클릭 2초 뒤 라벨이 '한줄 복사'로 복원되지 않음: {d['tft_double_after_2s']!r}"
    )

    # (b) LoL: 스크립트 순서 + 한글명 변환
    scripts = d["lol_scripts"]
    assert "tierq-269a-lol-names.js" in scripts and "tierq-251b-lol-summoner.js" in scripts
    assert scripts.index("tierq-269a-lol-names.js") < scripts.index("tierq-251b-lol-summoner.js")
    lp = d["lol_page"]
    assert lp["ashe"] == "애쉬" and lp["yi"] == "마스터 이"
    assert lp["q420"] == "솔로 랭크" and lp["q450"] == "칼바람 나락"
    assert '<b class="t268a-mchamp">애쉬</b>' in lp["row"]
    assert "솔로 랭크" in lp["row"] and "46분" in lp["row"]
    assert lp["queueName400"] == "일반 게임"

    # (c) Pokemon 390px 카드
    pk = d["pokemon"]
    assert pk["visible"] is True
    assert pk["right"] <= pk["innerWidth"] + 1, (pk["right"], pk["innerWidth"])
    assert pk["overflowX"] <= 1, pk["overflowX"]
    for needle in ("New Year's Campaign 2027", "앰파르나이트", "2,027 VP", "우편함",
                   "2027-01-01 11:00", "01-14 10:59 KST", "한국어 공지 미게시"):
        assert needle in pk["text"], needle
    assert pk["href"] == NY_URL

    # (d) 페이지 오류 0
    assert not d["errors"], d["errors"][:3]


# --------------------------------------------------------------------------- #
# 5) nexa-shared-data.js sha256 불변
# --------------------------------------------------------------------------- #
def test_nexa_shared_data_sha256_unchanged():
    assert hashlib.sha256(SHARED_JS.read_bytes()).hexdigest() == NEXA_SHARED_SHA


def main() -> int:
    test_tft_m1a_copy_source_fix()
    print("PASS test_tft_m1a_copy_source_fix")
    test_lol_names_script_wiring_source()
    print("PASS test_lol_names_script_wiring_source")
    if NODE:
        test_lol_names_node_with_map()
        print("PASS test_lol_names_node_with_map")
        test_lol_names_node_fallback_without_map()
        print("PASS test_lol_names_node_fallback_without_map")
    else:
        print("[SKIP] node 없음 — LoL 한글명 node 런타임 검증 생략")
    test_pokemon_ny2027_card_source()
    print("PASS test_pokemon_ny2027_card_source")
    if NODE and HAS_PLAYWRIGHT and not _dist_missing():
        d = _playwright_checks()
        test_playwright_tft_lol_pokemon()
        print(f"PASS test_playwright_tft_lol_pokemon — TFT single={d['tft_single_after_2s']!r} · "
              f"double={d['tft_double_after_2s']!r} · LoL={d['lol_page']['ashe']}/{d['lol_page']['q420']} · "
              f"pokemon 390 {d['pokemon']['width']}x{d['pokemon']['height']}")
    else:
        reason = _dist_missing() or ("node 없음" if not NODE else "playwright 미설치")
        print(f"[SKIP] Playwright 검증 생략 — {reason}")
    test_nexa_shared_data_sha256_unchanged()
    print("PASS test_nexa_shared_data_sha256_unchanged")
    print("274a ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
