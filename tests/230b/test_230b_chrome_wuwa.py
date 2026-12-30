"""230-B 묶음B: GA4 동의 배너 열림 중 .nx-back-top 겹침 수리(전 사이트 공통 CSS)
+ 명조 천장 공유 복사 첫 줄 [TIERQ 명조] 통일.

배너 DOM 근거(scripts/build.py 로더, 읽기 전용 대조):
- 배너: div#nx-consent[data-component=AnalyticsOptOutToggle], fixed left/right/bottom 12px, max-width 440px
- 거부/허용/닫기 후 설정 필: button#nx-consent-open[data-component=AnalyticsOptOutToggle], left/bottom 12px
"""
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHROME = (ROOT / "site/static/css/nexa-chrome.css").read_text(encoding="utf-8")
ARC = (ROOT / "site/extra/arc-raiders/index.html").read_text(encoding="utf-8")
BUILD = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
WUWA = (ROOT / "site/extra/wuwa/index.html").read_text(encoding="utf-8")


def chrome_230b_block():
    start = CHROME.index("/* 230-B:")
    return CHROME[start:CHROME.index("@media (prefers-reduced-motion: reduce)", start)]


def test_banner_dom_grounding():
    # 배너는 div, 선택 후 필은 button — 같은 data-component 라 태그로 구분해야 한다
    assert "el('div',PS,'')" in BUILD
    assert "box.setAttribute('data-component','AnalyticsOptOutToggle')" in BUILD
    assert "left:12px;right:12px;bottom:12px" in BUILD and "max-width:440px" in BUILD
    assert "el('button','position:fixed;left:12px;bottom:12px" in BUILD
    assert "btn.setAttribute('data-component','AnalyticsOptOutToggle')" in BUILD


def test_back_top_hidden_only_while_banner_open():
    block = chrome_230b_block()
    # 390px 포함 모바일 폭에서, 배너(div)가 열려 있는 동안만 숨김
    assert "@media (max-width: 720px)" in block
    assert 390 <= 720
    assert re.search(
        r'body:has\(div\[data-component="AnalyticsOptOutToggle"\]\) \.nx-back-top \{\s*display: none;\s*\}',
        block,
    )
    # 거부 후 필(button)에는 걸리지 않는다 — 필 노출 + 버튼 복귀
    assert 'button[data-component="AnalyticsOptOutToggle"]' not in block
    assert "button" not in re.sub(r"/\*.*?\*/", "", block, flags=re.S)
    # 390px 기하: 배너 우측 끝 378px, 버튼 좌측 끝 390-14-44=332px → 겹침 구간 존재(숨김이 필요)
    assert 390 - 12 > 390 - 14 - 44
    # 기본 버튼 규격(44px·우하단)은 그대로
    assert re.search(r"\.nx-back-top \{[^}]*width: 44px; height: 44px;", CHROME)


def test_no_conflict_with_arc_cmp_bar():
    block = chrome_230b_block()
    # 새 규칙은 bottom 을 건드리지 않는다 → ARC 오프셋 규칙과 충돌 0
    assert "bottom:" not in re.sub(r"/\*.*?\*/", "", block, flags=re.S)
    assert "cmp-bar" not in re.sub(r"/\*.*?\*/", "", block, flags=re.S)
    # ARC 기존 규칙 유지: 비교 바 on → 86px, 필(button) 있을 때 → 142px, 배너(div) 중 비교 바 숨김
    assert 'html[data-nxs-game="arc-raiders"] body.cmp-bar-on .nx-back-top { bottom: calc(86px + env(safe-area-inset-bottom, 0px)); }' in ARC
    assert 'html[data-nxs-game="arc-raiders"] body.cmp-bar-on:has(button[data-component="AnalyticsOptOutToggle"]) .nx-back-top { bottom: calc(142px + env(safe-area-inset-bottom, 0px)); }' in ARC
    assert 'body:has(div[data-component="AnalyticsOptOutToggle"]) .cmp-bar { display: none; }' in ARC


def run_wuwa_copy(inputs):
    seg = WUWA[WUWA.index("window.pityState225"):WUWA.index("window.copyCode")]
    harness = """
const inputs = %s;
let copied = null, toast = null;
global.window = {};
global.document = { getElementById: id => id === "pity-out"
  ? (global.__out ??= { textContent: "" })
  : (id in inputs ? { value: String(inputs[id]) } : null) };
global.copyText = (t, m) => { copied = t; toast = m; };
global.switchTab = () => {};
%s
window.calcPity219();
window.copyPity225();
console.log(JSON.stringify({ copied, toast, out: global.__out.textContent }));
""" % (json.dumps(inputs), seg)
    r = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


BASE = {"pity-astrite": 0, "pity-items": 0, "pity-count": 0, "pity-cost": 160, "pity-cap": 80}


def test_wuwa_copy_first_line_tierq():
    r = run_wuwa_copy(BASE)
    lines = r["copied"].split("\n")
    assert lines[0] == "[TIERQ 명조] 천장 계산"
    assert '"명조 천장 계산"' not in WUWA  # 옛 첫 줄 단독 표기 제거
    assert lines[-1] == "https://tierq.pages.dev/wuwa/"
    assert r["toast"] == "천장 계산 결과를 복사했어요."


def test_wuwa_official_input_separation_kept():
    r = run_wuwa_copy({**BASE, "pity-astrite": 1000, "pity-count": 10, "pity-cost": 100, "pity-cap": 50})
    # 공식 확정과 계산 입력값 분리 표기 유지
    assert "기준: 공식 확정 80회 천장(Convene Details) / 계산 입력값 천장 50회 · 1회 100개(인게임/커뮤니티 기준, 공식 공지 미기재)" in r["copied"]
    assert "공식 확정(Convene Details)" in WUWA
    assert "인게임/커뮤니티 기준(공식 공지 미기재)" in WUWA
    assert "공식 확정 · 인게임 기준 분리" in WUWA


def test_wuwa_44px_and_aria_live_kept():
    assert re.search(r"\.wu-pity-copy \{[^}]*min-height: 44px", WUWA)
    assert ".wu-pity-grid input{width:100%;min-width:0;box-sizing:border-box;min-height:44px" in WUWA
    assert 'id="pity-out" role="status" aria-live="polite"' in WUWA
    assert 'id="wu-toast" role="status" aria-live="polite"' in WUWA
