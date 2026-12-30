import json, pathlib, re, subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
W = (ROOT / "site/extra/wuwa/index.html").read_text()

def run_js(inputs):
    seg = W[W.index("window.pityState225"):W.index("window.copyCode")]
    harness = """
const inputs = %s;
let copied = null, toast = null, tab = null;
global.window = {};
global.document = { getElementById: id => id === "pity-out"
  ? (global.__out ??= { textContent: "" })
  : (id in inputs ? { value: String(inputs[id]) } : null) };
global.copyText = (t, m) => { copied = t; toast = m; };
global.switchTab = n => { tab = n; };
%s
window.calcPity219();
window.copyPity225();
console.log(JSON.stringify({ state: window.pityState225(), out: global.__out.textContent, copied, toast }));
""" % (json.dumps(inputs), seg)
    r = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)

BASE = {"pity-astrite": 0, "pity-items": 0, "pity-count": 0, "pity-cost": 160, "pity-cap": 80}

def test_225b_copy_default():
    r = run_js(BASE)
    assert r["state"] == {"astrite": 0, "items": 0, "cost": 160, "cap": 80, "pulls": 0,
                           "count": 0, "need": 80, "short": 80, "needAstrite": 12800}
    assert r["out"] == "지금 뽑을 수 있는 횟수 0회 · 천장까지 80회 · 부족 80회 (별의 소리 12,800개 더 필요)"
    assert "보유 별의 소리 0개" in r["copied"] and "천장까지 80회 남음" in r["copied"]
    assert "추가로 필요한 별의 소리 12,800개 (부족 80회)" in r["copied"]
    assert r["copied"].endswith("https://tierq.pages.dev/wuwa/")
    assert "공식 확정 80회 천장(Convene Details)" in r["copied"]
    assert "인게임/커뮤니티 기준, 공식 공지 미기재" in r["copied"]
    assert r["toast"] == "천장 계산 결과를 복사했어요."

def test_225b_copy_uses_current_inputs():
    r = run_js({**BASE, "pity-astrite": 3200, "pity-items": 2, "pity-count": 40})
    assert (r["state"]["pulls"], r["state"]["need"], r["state"]["short"], r["state"]["needAstrite"]) == (22, 40, 18, 2880)
    assert r["out"] == "지금 뽑을 수 있는 횟수 22회 · 천장까지 40회 · 부족 18회 (별의 소리 2,880개 더 필요)"
    assert "보유 별의 소리 3,200개 · 튜닝 아이템 2개 (지금 22회)" in r["copied"]
    assert "현재 천장 카운트 40회 · 천장까지 40회 남음" in r["copied"]
    assert "추가로 필요한 별의 소리 2,880개" in r["copied"]

def test_225b_copy_reachable_and_edited_basis():
    r = run_js({**BASE, "pity-astrite": 12800})
    assert r["state"]["short"] == 0 and "추가로 필요한 별의 소리 0개 · 천장 도달 가능" in r["copied"]
    r = run_js({**BASE, "pity-astrite": 1000, "pity-count": 10, "pity-cost": 100, "pity-cap": 50})
    assert (r["state"]["pulls"], r["state"]["need"], r["state"]["needAstrite"]) == (10, 40, 3000)
    # 입력으로 바꾼 기준은 공식 확정 80회와 섞지 않는다
    assert "계산 입력값 천장 50회 · 1회 100개" in r["copied"]
    assert "공식 확정 80회 천장" in r["copied"]

def test_225b_button_and_reuse():
    assert 'class="wu-pity-copy" onclick="copyPity225()"' in W
    assert re.search(r"\.wu-pity-copy \{[^}]*min-height: 44px", W)
    seg = W[W.index("window.copyPity225"):W.index("window.goPity225")]
    assert "copyText(lines.join" in seg and "navigator.clipboard" not in seg  # 기존 클립보드+폴백 재사용
    assert "navigator.clipboard.writeText" in W and "legacyCopy" in W
    assert 'id="wu-toast" role="status" aria-live="polite"' in W
    assert W.count("https://tierq.pages.dev/wuwa/") == 1  # 고정 링크는 복사문에만
    for i in ("pity-astrite", "pity-items", "pity-count", "pity-cost", "pity-cap", "pity-out"):
        assert f'id="{i}"' in W

def test_225b_first_screen_390():
    css = W[W.index("/* 225-B:"):W.index("</style>", W.index("/* 225-B:"))]
    assert "@media (max-width: 430px)" in css
    assert ".wu-eyebrow, .d72-steps, .wu-hero-side .nx-chip { display: none; }" in css  # 중복 안내 접기
    assert ".wu-hero-inner { gap: 10px; padding: 10px 0; }" in css
    for sel in (".nx-intro-more summary", ".d69-check label", ".d71-next button"):
        assert re.search(re.escape(sel) + r" \{[^}]*min-height: 44px", css), sel
    assert ".wu-version-tag { width: 100%; min-height: 72px" in css  # CLS 예약
    assert ".d71-dday { min-height: 18px" in css
    assert "#pity-out{min-height:2.6em}" in W
    assert ".wu-quick-n { min-width: 2.2em" in css
    assert all(float(v) >= 11.5 for v in re.findall(r"font-size: ([\d.]+)px", css))  # 글자 하한
    # 첫 화면에서 핵심 계산기로 바로 진입
    assert 'class="wu-quick-btn wu-quick-btn--pity" onclick="goPity225()"' in W
    assert 'id="pity-card"' in W and 'switchTab("tower")' in W[W.index("window.goPity225"):]
