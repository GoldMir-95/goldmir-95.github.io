"""146-B 오버레이 UI 테스트 (overlay-app/ui 이관·보강본, 로컬 정적 검증·네트워크 없음).
규격: 투명도 40~95%, 360×520 가로 스크롤 0, 위젯 3종(TFT 피벗/LoL 3택/실버 초성검색),
Alt+X·Alt+C 안내, 대비 4.5:1, 키보드 100%.
pytest 없이도 `python3 tests/146b/test_146b_overlay_ui.py`로 실행 가능."""
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OV = ROOT / "overlay-app" / "ui"
html = (OV / "index.html").read_text(encoding="utf-8")
css = (OV / "overlay.css").read_text(encoding="utf-8")
js = (OV / "overlay.js").read_text(encoding="utf-8")
spec = (ROOT / "docs" / "146b-overlay-design-spec.md").read_text(encoding="utf-8")
fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# 파일 존재 + 크기 예산 (저사양)
for f in ["index.html", "overlay.css", "overlay.js"]:
    check(f"exists overlay-app/ui/{f}", (OV / f).is_file())
total = sum((OV / f).stat().st_size for f in ["index.html", "overlay.css", "overlay.js"])
check(f"size budget <=40KB ({total}B)", total <= 40_000)

# 게이트 뒤 운영 미노출
check("gate param proto=146b", 'get("proto") === "146b"' in js and "?proto=146b" in html)
check("noindex", 'name="robots" content="noindex,nofollow"' in html)
check("overlay hidden by default",
      'id="overlay"' in html and "hidden" in html.split('id="overlay"')[1][:120])
check("gate screen present", 'id="gate"' in html)

# 규격: 360×520 · 가로 스크롤 0
check("size tokens 360x520", "--nxo-width:360px" in css and "--nxo-height:520px" in css)
check("height capped 520", "height:min(var(--nxo-height)" in css)
check("no horizontal scroll",
      "html,body{overflow-x:hidden}" in css and "overflow-x:hidden" in css
      and "overflow-y:auto" in css)
check("3-pick grid minmax(0,1fr)", "repeat(3,minmax(0,1fr))" in css)
check("border-box", "box-sizing:border-box" in css)

# 규격: 투명도 40~95%
check("opacity slider 40-95",
      'id="opacity"' in html and 'min="40"' in html and 'max="95"' in html)
check("opacity clamp in js", "OPACITY_MIN = 40" in js and "OPACITY_MAX = 95" in js)
check("opacity % output", 'id="opacity-value"' in html and "92%" in html)
check("low-opacity contrast warning", "대비" in js and "clamped < 70" in js)

# 규격: 대비 4.5:1 (솔리드 배경 근사 #10141c 기준 계산)
def _lum(hexs):
    c = [int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _ratio(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _token(name):
    m = re.search(rf"--nxo-{name}:(#[0-9a-fA-F]{{6}})", css)
    assert m, name
    return m.group(1)


for name in ("text", "muted", "accent"):
    r = _ratio(_token(name), "#10141c")
    check(f"contrast {name} >= 4.5 ({r:.2f})", r >= 4.5)
r = _ratio(_token("accent-ink"), _token("accent"))
check(f"contrast accent-ink on accent >= 4.5 ({r:.2f})", r >= 4.5)

# 위젯 3종: TFT 피벗 / LoL 3택 / 실버 초성검색
for tab in ["tft", "lol", "silver"]:
    check(f"widget tab+panel {tab}",
          f'id="tab-{tab}"' in html and f'id="panel-{tab}"' in html
          and f'aria-controls="panel-{tab}"' in html)
check("tablist role", 'role="tablist"' in html and html.count('role="tabpanel"') == 3)
check("widget labels", "TFT 피벗" in html and "LoL 증강" in html
      and "실버 팰리스" in html and "초성 검색" in html)
check("sample-data badges >=3", html.count("샘플 데이터") >= 3)

# 단축키 Alt+X·Alt+C 안내 + 구현 (구 Alt+`/Alt+P 잔재 없음)
check("Alt+X/C 안내 (힌트+푸터)", html.count("Alt+X") >= 1 and html.count("Alt+C") >= 2
      and "<kbd>X</kbd>" in html and "<kbd>C</kbd>" in html)
check("Alt+X toggle impl", 'key === "x"' in js)
check("Alt+C passthrough impl", 'key === "c"' in js)
check("no legacy hotkeys", "Alt+`" not in html + js and "Alt+P" not in html + js)

# 키보드 100%: 탭 화살표 이동, 포커스 규칙
for token in ["ArrowRight", "ArrowLeft", "Home", "End", "selectTab(TABS[next], true)",
              "e.altKey", "e.isComposing", "Escape", "overlay.inert = true",
              "lastFocused.focus()", "showOverlay(false)", '"1", "2", "3"']:
    check(f"keyboard/focus rule: {token}", token in js)
check("focus-visible outline", ":focus-visible" in css)
check("no autofocus steal", "autofocus" not in html)
check("roving tabindex markup", 'tabindex="-1"' in html)

# 저사양: 외부 자원/폴링 금지. fetch 는 152-B ETag 계약 헬퍼(명시 refresh 시에만,
# 자동 호출·폴링 없음)만 허용한다.
for bad in ["XMLHttpRequest", "WebSocket", "setInterval",
            "requestAnimationFrame"]:
    check(f"no {bad}", bad not in js)
check("etag fetcher explicit-only", "createEtagFetcher" in js
      and "If-None-Match" in js and ".refresh()" not in js)
check("no external urls", not re.search(r"https?://", html + css + js))
check("css no import/url", "@import" not in css and "url(" not in css)
check("lowspec mode kills blur", ".is-lowspec" in css and "backdrop-filter:none" in css)
check("reduced motion", "prefers-reduced-motion" in css)
check("result cap 8", "MAX_RESULTS = 8" in js)

# 스펙 문서: 비범위·규격 명시
check("spec: no desktop/in-game integration",
      "실제 데스크톱 앱" in spec and "인게임 연동" in spec and "비범위" in spec)
check("spec: 규격 표", all(s in spec for s in
      ("360×520", "40~95%", "4.5:1", "Alt+X", "Alt+C", "키보드")))

# JS 문법 + 순수 로직 실행 (node)
node = shutil.which("node")
check("node available", node is not None)
if node:
    r = subprocess.run([node, "--check", str(OV / "overlay.js")],
                       capture_output=True, text=True)
    check("node --check overlay.js", r.returncode == 0)

    def extract(start, end):
        return js[js.index(start):js.index(end)]

    snippet = "\n".join([
        "const MAX_RESULTS = 8;",
        extract("const COMPONENTS", "/* ---------- 초성 검색"),
        extract("const CHOSEONG", "/* ---------- TFT 피벗"),
        "const owned = new Set();",
        extract("function tftPivots()", "function renderTft()"),
        """
        const assert = require('assert');
        assert.strictEqual(choseongOf('실버기사'), 'ㅅㅂㄱㅅ');
        assert.strictEqual(choseongOf('팰리스'), 'ㅍㄹㅅ');
        assert.ok(silverSearch('ㅅㅂ').some(([n]) => n === '실버 기사'));
        assert.ok(silverSearch('ㅍㄹㅅ').some(([n]) => n === '팰리스 마법사'));
        assert.ok(silverSearch('기사').some(([n]) => n === '실버 기사'));
        assert.strictEqual(silverSearch('없는이름').length, 0);
        owned.add('B.F. 대검'); owned.add('연습용 장갑');
        const top = tftPivots()[0];
        assert.strictEqual(top.name, '무한의 대검');
        assert.strictEqual(top.missing.length, 0);
        owned.clear(); owned.add('여신의 눈물');
        const mana = tftPivots().find(r => r.name === '푸른 파수꾼');
        assert.deepStrictEqual(mana.missing, ['여신의 눈물']);
        console.log('JS_LOGIC_OK');
        """,
    ])
    r = subprocess.run([node, "-e", snippet], capture_output=True, text=True)
    check("JS logic: choseong/silver/tft pivot",
          r.returncode == 0 and "JS_LOGIC_OK" in r.stdout)
    if r.returncode != 0:
        print(r.stdout, r.stderr)


def test_overlay_ui():
    assert not fails, fails


if __name__ == "__main__":
    print(f"\n{'ALL PASS' if not fails else 'FAILED: ' + ', '.join(fails)}")
    sys.exit(1 if fails else 0)
