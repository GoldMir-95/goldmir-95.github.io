"""141-B 델타 검증: 포켓몬 3초 스캔·ARC 도구 칩·ANANTA 미니멀·codes 미사용 배지·
도구 ?s= 복원·Next 컴포넌트 5종. 순수 코덱은 node 로 실제 실행, 나머지는 정적 계약.
빌드(scripts/data/dist)는 건드리지 않는다."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def node(expr):
    out = subprocess.run(["node", "-e", expr], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_tool_share_codec_roundtrip_and_guards():
    js = json.dumps(str(ROOT / "site/static/js/nexa-tool-share.js"))
    r = node(f"""
const m = require({js});
const enc = m.encodeState({{b:"2", a:"x y", empty:"", "타입":"불꽃"}});
console.log(JSON.stringify([enc, m.decodeState(enc),
  m.decodeState("bad~.x~ok.1~%E0%A4%A.z"),
  m.encodeState({{k:"x".repeat(900)}}),
  m.decodeState("k." + "x".repeat(900))]));
""")
    assert r[0].startswith("a.x%20y~b.2~")  # 정렬·빈값 제외·인코딩
    assert r[1] == {"a": "x y", "b": "2"}  # 비ASCII 키는 복원에서 버림(필드 키 계약)
    assert r[2] == {"ok": "1"}          # 깨진 토큰·빈 키 버림
    assert r[3] == "" and r[4] == {}    # 길이 상한 초과 시 공유 안 함


def test_tool_share_wiring_all_15_tools():
    share = read("site/static/js/nexa-tool-share.js")
    assert "[data-tool-content]" in share and "결과 링크 복사" in share
    assert 'dispatchEvent(new Event("change"' in share  # 복원 후 계산기 재실행
    loader = read("site/static/js/tool-pages.js")
    assert "nexa-tool-share.js" in loader  # 빌더가 싣는 유일한 도구 JS에서 연결
    tools = json.loads(read("data/tool-pages.json"))["tools"]
    assert len([t for t in tools if t.get("status") == "published"]) == 15
    css = read("site/static/css/tool-pages.css")
    assert ".tc-share-link141" in css and "position: sticky" in css


def test_pokemon_3sec_scan():
    html = read("site/extra/pokemon/index.html")
    assert 'id="pk-scan"' in html and "3초 스캔" in html
    assert "가장 아픈 타입" in html and "받아주기" in html and "자속으로 잘 박힘" in html
    # 스캔은 counts 보다 먼저(첫 화면), 기존 buckets 파생만 사용
    assert html.index('id="pk-scan"') < html.index('class="counts"')


def test_arc_quick_tool_chips():
    html = read("site/extra/arc-raiders/index.html")
    assert 'id="arc-quick141"' in html and "toggleQuick141" in html
    assert "renderQuick141(); /* 141-B */" in html  # renderPlanSum 동기화
    assert "applyPlanToForm();" in html.split("function toggleQuick141")[1][:400]


def test_codes_unused_badge_always_visible():
    html = read("site/extra/codes/index.html")
    assert "(unused > 0 ? '' : ' hidden')" in html        # 전부 미사용이어도 표시
    assert 'if (unused > 0) badge.removeAttribute("hidden")' in html
    assert "hasUsed ? '' : ' hidden'" not in html          # 옛 역설 제거


def test_ananta_minimal_no_invented_facts():
    html = read("site/extra/ananta/index.html")
    for route in ("tools/calculator/", "map/", "characters/"):
        assert route in html
    assert "확인되지 않은" in html
    assert "20" not in html.split("<main")[1]  # 본문에 날짜·수치 발명 없음


def test_next_components_contract():
    base = ROOT / "nextjs-app/src/components"
    names = ["HeaderSwitcher", "GlobalSearchModal", "MissionSearchClient",
             "CouponCopyBadge", "AnalyticsOptOutToggle"]
    for n in names:
        text = (base / f"{n}.tsx").read_text(encoding="utf-8")
        assert '"use client"' in text and f'data-component="{n}"' in text
    assert "aria-current" in read("nextjs-app/src/components/HeaderSwitcher.tsx")
    modal = read("nextjs-app/src/components/GlobalSearchModal.tsx")
    assert 'aria-modal="true"' in modal and "Escape" in modal and "onZeroResult" in modal
    coupon = read("nextjs-app/src/components/CouponCopyBadge.tsx")
    assert "미사용" in coupon and "navigator.clipboard.writeText(code)" in coupon
    toggle = read("nextjs-app/src/components/AnalyticsOptOutToggle.tsx")
    assert "initialOptedOut = true" in toggle  # 동의 전 수집 없음
    css = read("nextjs-app/src/app/globals.css")
    assert "--nx-accent: #c9184a" in css and "min-height: 44px" in css
