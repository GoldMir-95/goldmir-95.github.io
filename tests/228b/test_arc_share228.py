"""228-B ARC: 1클릭 공유 포맷 통일 + 스킬/추출 아코디언 390px 압축.

실행: python3 -m pytest tests/228b/test_arc_share228.py -q
공유문은 복사본 로직이 아니라 페이지에서 실제 함수를 추출해 node로 평가한다.
"""
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/arc-raiders/index.html").read_text(encoding="utf-8")


def test_share_button_44px_and_wiring():
    assert 'data-228b="arc-share"' in HTML
    assert 'onclick="copyArcShare228()"' in HTML
    assert re.search(r"\.arc-share228 button\{[^}]*min-height:44px;min-width:44px", HTML)
    assert ".arc-share228 button:focus-visible" in HTML
    # 스킬 공유/초기화 버튼도 44px
    assert ".sk217-head .btn{min-height:44px;min-width:44px}" in HTML


def test_share_format_static():
    # #396 메이플·명조 규격: [TIERQ …] 머리 + 고정 URL (현재 주소 의존 금지)
    assert "'[TIERQ ARC Raiders] 무기 '" in HTML
    assert "var ARC_SHARE_URL228 = 'https://tierq.pages.dev/arc-raiders/';" in HTML
    assert "ARC_SHARE_URL228 + '#skills=' + enc" in HTML
    # aria-live 토스트 재사용 + 클립보드 폴백(textarea/execCommand)
    assert 'el.setAttribute("aria-live", "polite")' in HTML
    assert "navigator.clipboard.writeText(text).then(done" in HTML
    assert "document.execCommand('copy')" in HTML
    assert "복사하지 못했어요. 직접 복사하세요: " in HTML
    # 스킬 공유 링크 복사도 같은 경로(고정 URL·토스트·폴백)로 연동
    assert "data-sk217-share>스킬 공유 링크 복사</button>" in HTML
    assert "copy228(url," in HTML
    assert "location.href.split('#')[0] + '#skills='" not in HTML


def test_accordion_390_compression_and_cmp_bar_no_overlap():
    m = re.search(r"@media\(max-width:430px\)\{(.*?)\n  \}\n</style>", HTML, re.S)
    assert m, "430px 압축 블록 없음"
    block = m.group(1)
    for needle in [
        ".sk217-grid{gap:6px}",
        ".sk217-tree{padding:8px}",
        ".sk217-tree h4{margin:0 0 2px",
        ".sk217-node{padding:2px 0",
        ".ex217 h4{margin:10px 0 4px",
        ".ex217 details{padding:2px 10px;margin:6px 0}",
        ".ex217 summary{min-height:44px}",  # 압축해도 터치 44px 유지
    ]:
        assert needle in block, needle
    # 하단 비교 고정 바(#395)와 겹침 0: 토스트를 바 위로, GA 필 있을 때 푸터 여백 확대
    assert "body.cmp-bar-on #nx-reset-toast{bottom:calc(86px" in HTML
    assert 'body.cmp-bar-on:has(button[data-component="AnalyticsOptOutToggle"]) #nx-reset-toast{bottom:calc(142px' in HTML
    assert 'body.cmp-bar-on:has(button[data-component="AnalyticsOptOutToggle"]) .foot{padding-bottom:152px}' in HTML
    # 기존 #395 규칙은 그대로
    assert "body.cmp-bar-on #view-weapons { padding-bottom: 88px; }" in HTML


def _run_node_share():
    """페이지에서 실제 공유 함수들을 추출해 평가하고 결과 JSON을 받는다."""
    script = r"""
const fs = require('fs');
const html = fs.readFileSync(process.argv[1], 'utf8');
function grab(re) { const m = html.match(re); if (!m) throw new Error('추출 실패: ' + re); return m[0]; }
// 실제 무기/맵/ARC 데이터(JSON 블록) 그대로 사용
const D = JSON.parse(html.match(/<script id="arc-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
let toast = [], copied = null, legacyValue = null;
global.document = {
  querySelector: () => null,
  createElement: () => ({ style: {}, select() {}, remove() {} }),
  body: { appendChild() {} },
  execCommand: () => { legacyValue = lastTa.value; return true; },
};
let lastTa = null;
const origCreate = global.document.createElement;
global.document.createElement = () => { lastTa = { style: {}, value: '', select() {}, remove() {} }; return lastTa; };
global.location = { hash: '' };
global.window = global;
// Node 내장 navigator(getter 전용)가 전역 대입을 가리므로 defineProperty로 교체한다
global.__nav = { clipboard: { writeText: t => { copied = t; return Promise.resolve(); } } };
Object.defineProperty(globalThis, 'navigator', { value: global.__nav, configurable: true });
const src = [
  'var W = ' + JSON.stringify(D.weapons) + ';',
  'var MAPS = ' + JSON.stringify(D.maps) + ';',
  'var ARCS = ' + JSON.stringify(D.arc) + ';',
  'var state = { cmp: [] };',
  'function wLabel(w) { return (w && w.ko) ? w.ko : (w ? w.n : ""); }',
  'function pickedWeapons() { return state.cmp.map(n => W.filter(w => w.n === n)[0]).filter(Boolean); }',
  'function resetToast(m) { toast.push(m); }',
  'function sk217State() { return {}; }',
  grab(/var ARC_SHARE_URL228 = .*;/),
  grab(/function copy228\(text, okMsg\) \{[\s\S]*?\n  \}/),
  grab(/function legacyCopy228\(text\) \{[\s\S]*?\n  \}/),
  grab(/function skillsEnc228\(alloc\) \{[\s\S]*?\n  \}/),
  grab(/function currentSkills228\(\) \{[\s\S]*?\n  \}/),
  grab(/function arcShareText228\(alloc\) \{[\s\S]*?\n  \}/),
  grab(/function copyArcShare228\(\) \{[\s\S]*?\n  \}/),
].join('\n');
eval(src);
(async () => {
  const out = {};
  out.plain = arcShareText228({});
  out.withSkills = arcShareText228({ conditioning_1: 3, mobility_2: 2, zero_node: 0 });
  state.cmp = ['Anvil', 'Tempest'];
  out.withCmp = arcShareText228({});
  state.cmp = [];
  copyArcShare228();
  await new Promise(r => setTimeout(r, 0));
  out.copied = copied; out.toast = toast.slice();
  // 클립보드 API 없음 → textarea 폴백
  delete global.__nav.clipboard;
  copy228('폴백텍스트', '폴백 완료');
  out.legacyValue = legacyValue; out.toast2 = toast.slice();
  // 클립보드 거부 + 폴백 실패 → 원문 안내 토스트
  global.__nav.clipboard = { writeText: () => Promise.reject(new Error('denied')) };
  global.document.execCommand = () => false;
  copy228('실패텍스트', '완료');
  await new Promise(r => setTimeout(r, 0));
  out.toast3 = toast.slice();
  console.log(JSON.stringify(out));
})();
"""
    proc = subprocess.run(
        ["node", "-e", script, str(ROOT / "site/extra/arc-raiders/index.html")],
        capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_share_text_actual_output():
    out = _run_node_share()
    plain = out["plain"].split("\n")
    assert len(plain) == 3, plain  # 3줄 핵심 요약
    assert plain[0].startswith("[TIERQ ARC Raiders] 무기 26종 · 맵 7종 · ARC 26종")
    assert "2.12.0" in plain[0] and "티어 2.9.0" in plain[0]
    assert plain[1].startswith("PvP S ") and " / PvE S " in plain[1]
    assert "앤빌" in plain[1]  # PvP·PvE 양쪽 S
    assert plain[2].endswith("https://tierq.pages.dev/arc-raiders/")
    assert "#skills=" not in out["plain"]  # 배분 없으면 해시 없음

    skills = out["withSkills"].split("\n")
    assert len(skills) == 3
    assert "스킬 5/76pt" in skills[2]
    assert skills[2].endswith(
        "https://tierq.pages.dev/arc-raiders/#skills=conditioning_1:3,mobility_2:2"
    )
    assert "zero_node" not in out["withSkills"]  # 0pt 노드는 제외

    cmp_lines = out["withCmp"].split("\n")
    assert cmp_lines[1].startswith("비교 중 2/3: 앤빌(PvE S·PvP S) · 템페스트(PvE B·PvP S)")

    assert out["copied"] == out["plain"]
    assert out["toast"] == ["요약 3줄과 링크를 복사했어요."]
    assert out["legacyValue"] == "폴백텍스트"
    assert out["toast2"][-1] == "폴백 완료"
    assert out["toast3"][-1] == "복사하지 못했어요. 직접 복사하세요: 실패텍스트"
