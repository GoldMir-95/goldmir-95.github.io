"""148-B 델타: 도구 ?s= 완성·결과 카드·포켓몬 위계/상성버튼/D-day·ARC 토스트/비교강조·ANANTA.
기존(141-B 공유 코덱, 122-B 선물/토스트, ARC cmp-win 등)은 재검증만 하고 델타를 본다."""
import json, pathlib, re, subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
read = lambda p: (ROOT / p).read_text(encoding="utf-8")

def node(expr):
    out = subprocess.run(["node", "-e", expr], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)

def lum(h):
    h = h.lstrip("#"); rgb = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return .2126 * rgb[0] + .7152 * rgb[1] + .0722 * rgb[2]

def ratio(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + .05) / (min(la, lb) + .05)

def comp(rgba, bg):
    r, g, b, a = rgba; bh = bg.lstrip("#")
    base = [int(bh[i:i+2], 16) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(round(a * f + (1 - a) * c) for f, c in zip((r, g, b), base))

def test_share_codec_empty_and_overflow():
    js = json.dumps(str(ROOT / "site/static/js/nexa-tool-share.js"))
    r = node(f"""const m=require({js});
console.log(JSON.stringify([m.encodeState({{a:"",b:"0"}},true),
  m.decodeState("a.~b.0"), m.fitsState({{k:"x".repeat(900)}}),
  m.encodeState({{a:""}})]));""")
    assert r == ["a.~b.0", {"a": "", "b": "0"}, False, ""]  # 빈값 복원·길이 판정·기존 동작 유지

def test_share_dom_restore_and_reserialize():
    out = subprocess.run(["node", str(ROOT / "tests/148b/share_dom_test.js"),
                          str(ROOT / "site/static/js/nexa-tool-share.js")],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert "share dom ok" in out.stdout

def test_share_wiring_delta():
    s = read("site/static/js/nexa-tool-share.js")
    for token in ("data-tc-tft-side", "data-tc-inv-count", "defaultChecked",
                  "execCommand", "tc-toast148", "MAX_FIELDS = 120"):
        assert token in s, token
    css = read("site/static/css/tool-pages.css")
    assert ".tc-toast148" in css and "38dvh" in css and "prefers-contrast" in css

def test_pokemon_hierarchy_aa_and_calc_button():
    html = read("site/extra/pokemon/index.html")
    assert "pk-calc148" in html and "상성 자동세팅해서 보기" in html
    assert "openCalc('${m.k}')\">상성</button>" in html  # TOP 행 → 상성 자동세팅+이동
    # 라이트/다크 배율 글자 AA (틴트 배경 합성 기준)
    light = [("#9f1239", (255,84,112,.18)), ("#9a3412", (255,157,92,.13)),
             ("#065f46", (4,120,87,.10)), ("#3d476b", (75,85,122,.12))]
    dark = [("#ff7d93", (255,84,112,.18)), ("#ffb47f", (255,157,92,.13)),
            ("#7fe3b7", (99,217,164,.11)), ("#cfd5ee", (139,147,181,.16))]
    for fg, tint in light: assert ratio(fg, comp(tint, "#f7f8ff")) >= 4.5, fg
    for fg, tint in dark: assert ratio(fg, comp(tint, "#162046")) >= 4.5, fg
    assert ".tt.hit4 .mul{font-size:20px}" in html  # ×4 위계

def test_pokemon_gift_dday_calendar():
    html = read("site/extra/pokemon/index.html")
    fn = re.search(r"function pkGiftDday148.*?\n  \}", html, re.S).group(0)
    r = node(fn + """
console.log(JSON.stringify([
  pkGiftDday148("2026-12-26", Date.UTC(2026,11,26,1,0)),   // KST 12-26 10시 → 오늘 마감
  pkGiftDday148("2026-12-27", Date.UTC(2026,11,26,1,0)),   // 내일 → D-1
  pkGiftDday148("2026-12-26", Date.UTC(2026,11,25,16,0))])); // KST 12-26 01시 → 오늘
""")
    assert r == [0, 1, 0]
    assert "오늘 마감" in html and "fallback148" in html  # 복사 폴백+토스트(기존)

def test_arc_compare_emphasis_and_copy_toast():
    html = read("site/extra/arc-raiders/index.html")
    assert "inset 0 0 0 2px var(--gold-2)" in html          # 우세 셀 강조
    assert 'html:not([data-theme="light"]) #cmp-tray' in html  # 다크 택티컬
    for msg in ("무기 비교를 복사했습니다", "로드아웃 프리셋을 복사했습니다",
                "공유 링크를 복사했습니다"):
        assert msg in html, msg
    assert ratio("#ffb37a", comp((249,115,22,.12), "#12161c")) >= 4.5
    assert ratio("#8a3d06", comp((180,83,12,.10), "#ffffff")) >= 4.5

def test_ananta_badge_source_chosung():
    html = read("site/extra/ananta/index.html")
    assert html.count('class="badge"') == 1 and ">출시 예정</span>" in html
    assert "https://www.anantagame.com/" in html and "공식 출처" in html
    assert "EXTRA_APPS" not in html and "소유자 몫" not in html  # 내부문구 제거
    assert "20" not in html.split("<main")[1].split("</main>")[0]  # 날짜·수치 발명 없음
    fn = re.search(r"var CHO=.*?window\.__ananta148=.*?\n", html, re.S).group(0)
    fn = fn.replace("window.__ananta148=", "globalThis.__ananta148=")
    # q/cards/empty 의존부 제거하고 순수 함수만 평가
    pure = re.search(r"var CHO=.*?return /\^\[ㄱ-ㅎ\]\+\$/\.test\(query\)&&chosung148\(text\)\.indexOf\(query\)>=0;\n  \}",
                     html, re.S).group(0)
    r = node(pure + """
console.log(JSON.stringify([match148("계산기 성장 재료","ㄱㅅㄱ"),
  match148("지도 방문 체크","ㅈㄷ"), match148("캐릭터","ㄱㅅㄱ"),
  match148("캐릭터","캐릭"), chosung148("계산기")]));""")
    assert r == [True, True, False, True, "ㄱㅅㄱ"]

def test_codes_unused_badge_exists_untouched():
    # codes는 147-B 담당 — 미사용 배지 존재만 확인(수정 없음)
    html = read("site/extra/codes/index.html")
    assert "co-chip-unused" in html and "미사용" in html
