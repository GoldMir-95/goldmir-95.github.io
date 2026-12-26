"""NEXA 146-B 오버레이 프로토타입 테스트 (로컬 정적 검증, 네트워크 없음)."""
import pathlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OV = ROOT / "prototypes" / "overlay"
html = (OV / "index.html").read_text(encoding="utf-8")
css = (OV / "overlay.css").read_text(encoding="utf-8")
js = (OV / "overlay.js").read_text(encoding="utf-8")
readme = (OV / "README.md").read_text(encoding="utf-8")
fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

# 파일 존재 + 크기 예산 (저사양)
for f in ["index.html", "overlay.css", "overlay.js", "README.md"]:
    check(f"exists {f}", (OV / f).is_file())
total = sum((OV / f).stat().st_size for f in ["index.html", "overlay.css", "overlay.js"])
check(f"size budget <=40KB ({total}B)", total <= 40_000)

# 게이트 뒤 운영 미노출
check("gate param proto=146b", 'get("proto") === "146b"' in js and "?proto=146b" in html)
check("noindex", 'name="robots" content="noindex,nofollow"' in html)
check("overlay hidden by default", 'id="overlay"' in html and "hidden" in html.split('id="overlay"')[1][:120])
check("gate screen present", 'id="gate"' in html)

# 3개 미니 창 탭
for tab in ["tft", "lol", "silver"]:
    check(f"tab+panel {tab}", f'id="tab-{tab}"' in html and f'id="panel-{tab}"' in html
          and f'aria-controls="panel-{tab}"' in html)
check("tablist role", 'role="tablist"' in html and html.count('role="tabpanel"') == 3)
check("sample-data badges >=3", html.count("샘플 데이터") >= 3)

# 단축키 + 포커스 충돌 방지
for token in ["e.altKey", "e.isComposing", "Escape", "overlay.inert = true",
              "lastFocused.focus()", "showOverlay(false)", '"1", "2", "3"']:
    check(f"focus/hotkey rule: {token}", token in js)
check("no autofocus steal", "autofocus" not in html)

# 저사양: 외부 자원/폴링/네트워크 금지
for bad in ["fetch(", "XMLHttpRequest", "WebSocket", "setInterval", "requestAnimationFrame"]:
    check(f"no {bad}", bad not in js)
check("no external urls", not re.search(r"https?://", html + css + js))
check("css no import/url", "@import" not in css and "url(" not in css)
check("slim width 360px token", "--nxo-width:360px" in css)
check("lowspec mode kills blur", ".is-lowspec" in css and "backdrop-filter:none" in css)
check("reduced motion", "prefers-reduced-motion" in css)
check("result cap 8", "MAX_RESULTS = 8" in js)

# 비범위 명시
check("README: no desktop/in-game integration",
      "실제 데스크톱 앱" in readme and "인게임 연동" in readme and "포함하지 않음" in readme)
check("README: focus + lowspec rules", "포커스 충돌 방지" in readme and "저사양" in readme)

# JS 문법 + 순수 로직 실행 (node)
node = shutil.which("node")
check("node available", node is not None)
if node:
    r = subprocess.run([node, "--check", str(OV / "overlay.js")], capture_output=True, text=True)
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
        assert.deepStrictEqual(mana.missing, ['여신의 눈물']); // 같은 재료 2개 필요 처리
        console.log('JS_LOGIC_OK');
        """,
    ])
    r = subprocess.run([node, "-e", snippet], capture_output=True, text=True)
    check("JS logic: choseong/silver/tft pivot", r.returncode == 0 and "JS_LOGIC_OK" in r.stdout)
    if r.returncode != 0:
        print(r.stdout, r.stderr)

print(f"\n{'ALL PASS' if not fails else 'FAILED: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
