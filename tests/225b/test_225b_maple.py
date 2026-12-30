"""225-B 메이플: 수익·90 한도·고정 링크 복사 + 390px 첫 화면 압축 회귀 테스트."""
import pathlib
import re
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = (ROOT / "site/extra/maplestory/index.html").read_text(encoding="utf-8")


def _css225():
    start = M.index("/* 225-B:")
    return M[start:M.index("</style>", start)]


def _copy_fn():
    start = M.index("function copyBossSummary()")
    return M[start:M.index("function copySfSummary()", start)]


def test_copy_button_and_toast_pattern():
    assert 'data-225b="boss-copy"' in M
    assert 'onclick="copyBossSummary()"' in M
    # 기존 복사 패턴 재사용: 클립보드 API + execCommand 폴백 + aria-live 토스트
    assert "navigator.clipboard.writeText" in M
    assert "document.execCommand('copy')" in M
    assert 'el.setAttribute("aria-live", "polite")' in M
    assert 'role", "status"' in M


def test_copy_reads_screen_values_and_fixed_link():
    fn = _copy_fn()
    for dom_id in ("sum-week", "sum-pick", "sum-pick-sub", "sum-cut",
                   "sum-id90", "sum-id90-sub"):
        assert f"$('{dom_id}').textContent" in fn, dom_id
    assert "https://tierq.pages.dev/maplestory/" in fn
    assert "본캐+타캐 " in fn and "총 수익 " in fn and "선택 보스 " in fn
    # 하드코딩 수익/한도 수치 금지(화면 계산값만 사용)
    assert not re.search(r"\d+\s*/\s*90", fn)
    assert "메소'" not in fn.replace("총 수익 '", "")


def test_copy_format_functional_node():
    node = shutil.which("node")
    assert node, "node 필요"
    harness = """
const texts = {
  'sum-week': '12억 3,456만 메소', 'sum-pick': '12종',
  'sum-pick-sub': '주간 12종 · 월간 1종', 'sum-cut': '2종',
  'sum-id90': '27 / 90개', 'sum-id90-sub': '메이플ID 판매 한도 (본캐 12 + 타캐 15)'
};
const $ = id => ({ textContent: texts[id] });
let state = { picked: { 0: true }, party: 1 };
let copied = null, toast = null;
const copyLine = (t, ok) => { copied = t; toast = ok; };
const resetToast = m => { toast = m; };
""" + _copy_fn() + """
copyBossSummary();
console.log(copied);
console.log(toast);
state = { picked: { 0: true }, party: 4 };
texts['sum-pick-sub'] = '체크한 주간 보스'; texts['sum-pick'] = '9종';
copyBossSummary();
console.log(copied);
state = { picked: {}, party: 1 }; copied = null;
copyBossSummary();
console.log(copied === null ? 'GUARD' : copied);
console.log(toast);
"""
    out = subprocess.run([node, "-e", harness], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    lines = out.stdout.strip().splitlines()
    assert lines[0] == ("[TIERQ 메이플] 주간 보스 결정석 총 수익 12억 3,456만 메소"
                        " · 선택 보스 주간 12종 · 월간 1종 (솔플) · 제외 2종"
                        " · 본캐+타캐 27 / 90개 (본캐 12 + 타캐 15)"
                        " · https://tierq.pages.dev/maplestory/"), lines[0]
    assert "복사했습니다" in lines[1]
    assert "선택 보스 9종 (4인 분배)" in lines[2]
    assert lines[3] == "GUARD" and "체크하세요" in lines[4]


def test_touch_44_and_font_floor():
    css = _css225()
    assert re.search(r"\.e70-copy\{min-height:44px", css)
    assert re.search(r"\.nx-intro-more summary\{min-height:44px", css)
    assert re.search(r"\.e65-q\{min-height:48px", css)
    for size in re.findall(r"font-size:([\d.]+)px", css):
        assert float(size) >= 11.5, size


def test_mobile_first_screen_compression():
    css = _css225()
    assert "@media (max-width:560px)" in css
    # 중복 안내 압축: 장식 eyebrow 숨김, 빠른 진입 3열 한 줄(설명 중복 제거)
    assert ".nx-eyebrow{display:none}" in css
    assert "grid-template-columns:repeat(3,minmax(0,1fr))" in css
    assert ".e65-q small{display:none}" in css
    # KPI·요약 칩 한 줄 스크롤 + 높이 예약(CLS 방지)
    assert re.search(r"\.nx-kpis\{[^}]*flex-wrap:nowrap[^}]*min-height:36px", css)
    assert re.search(r"\.nx-strip-art\{[^}]*flex-wrap:nowrap[^}]*min-height:44px", css)
    assert re.search(r"#boss-msg\{min-height:37px\}", css)
    # 여백 압축
    assert ".nx-strip-inner{padding:14px 0 12px" in css
    assert ".nx-layout{padding-top:12px}" in css
    assert ".e70-copy{width:100%" in css


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("225b all passed")
