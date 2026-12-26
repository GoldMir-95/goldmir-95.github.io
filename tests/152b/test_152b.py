"""152-B: /lfg 목적태그·티어·매너배지·원클릭 신고/차단·게이트 기본 OFF,
overlay 투명도 40~95·다크글래스 360x520·3위젯·ETag 304 계약·키보드 100%.
실시간 백엔드 없음: 자동 fetch/폴링/가짜 실시간 주장 금지 검증 포함."""
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
LFG = ROOT / "nextjs-app/src/components/LfgBoardClient.tsx"
PAGE = ROOT / "nextjs-app/src/app/lfg/page.tsx"
UI = ROOT / "overlay-app/ui"


def read(p):
    return p.read_text(encoding="utf-8")


def test_lfg_purpose_tags_tier_mic_countdown_modal():
    t = read(LFG)
    for label in ("랭크 듀오", "증바람", "보스 협동", "초반 퀘스트"):
        assert label in t, label
    for slug in ("ranked-duo", "aram", "boss-coop", "early-quest"):
        assert f'slug: "{slug}"' in t, slug
    # 티어 필터 + 마이크 필터 + 만료 카운트다운 + 10초 등록 모달
    assert 'aria-label="티어 필터"' in t and "LFG_TIERS" in t
    assert ".filter((p) => !f.tier || p.tier === f.tier)" in t
    assert 'aria-label="마이크 필터"' in t
    assert "formatCountdown" in t and "만료까지" in t
    assert "+ 10초 만에 모집하기" in t and 'role="dialog"' in t
    assert "initialTier={tier}" in t  # 필터값 미리 채움(10초 등록)


def test_lfg_manner_badge_only_from_injected_score():
    t = read(LFG)
    assert "mannerScore?: number" in t and "매너 우수" in t and "매너 좋음" in t
    # 내 글 생성 시 매너 점수를 만들지 않는다(자체 산정 금지)
    create = t.split("onCreate({")[1].split("});")[0]
    assert "mannerScore" not in create
    # 순수 함수 실제 실행: 점수 없으면 배지 없음
    fn = re.search(r"export function mannerBadge.*?\n}", t, re.S).group(0)
    fn = fn.replace("export function mannerBadge(score?: number): string | null",
                    "function mannerBadge(score)")
    out = subprocess.run(
        ["node", "-e", fn + ";console.log(JSON.stringify(["
         "mannerBadge(undefined),mannerBadge(95),mannerBadge(70),mannerBadge(10)]))"],
        capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [None, "매너 우수", "매너 좋음", None]


def test_lfg_one_click_report_block_with_undo():
    t = read(LFG)
    assert "confirmBlock" not in t and "차단 확정" not in t  # 2단계 확인 제거
    assert 'setLastAction({ kind: "report", postId: p.id })' in t
    assert 'setLastAction({ kind: "block", authorId: p.authorId })' in t
    assert "되돌리기" in t and "이 기기에만 적용" in t
    # 만료/신고/차단 글 제외 규칙 유지
    assert "blockedAuthorIds" in t and "hiddenIds" in t and "isExpired" in t


def test_lfg_gate_default_off_dom_zero_no_fake_realtime():
    page, t = read(PAGE), read(LFG)
    # 라우트 게이트 기본 OFF: 명시 "1"일 때만 마운트
    assert 'process.env.NEXT_PUBLIC_NEXA_LFG_ENABLED === "1"' in page
    assert "enabled={LFG_GATE_ENABLED}" in page
    assert "준비 중입니다" in page
    # 컴포넌트 게이트: OFF면 내부 미마운트(DOM 0)
    assert "if (!enabled || (enabledGames !== undefined && enabledGames.length === 0))" in t
    assert "return <LfgBoardInner" in t
    # 가짜 실시간 주장/서버 전송 없음
    for bad in ("fetch(", "WebSocket", "실시간으로", "지금 접속 중"):
        assert bad not in t and bad not in page, bad
    assert "서버 공유·실시간 수신은 아직" in t


def test_overlay_glass_360x520_opacity_slider():
    html, css, js = read(UI / "index.html"), read(UI / "overlay.css"), read(UI / "overlay.js")
    assert "--nxo-width:360px" in css and "--nxo-height:520px" in css
    assert "backdrop-filter:blur(14px)" in css and "linear-gradient" in css  # 다크 글래스
    assert 'id="opacity" type="range" min="40" max="95"' in html
    assert "OPACITY_MIN = 40, OPACITY_MAX = 95" in js
    assert "Math.min(OPACITY_MAX, Math.max(OPACITY_MIN" in js  # clamp
    assert "nexa:overlay-ui:v1" in js  # 설정 이 기기 저장
    # 게이트 기본 OFF 유지
    assert 'get("proto") === "146b"' in js and "overlay.inert = true" in js


def test_overlay_three_widgets_keyboard_100():
    html, js = read(UI / "index.html"), read(UI / "overlay.js")
    for wid in ("panel-tft", "panel-lol", "panel-silver"):
        assert f'id="{wid}"' in html
    assert "샘플 데이터" in html and "실시간 메타 데이터가 아닙니다" in html
    # 키보드: 탭 화살표/Home/End, 재료 칩 이동, Alt 단축키, Esc, IME 보호
    for needle in ('e.key === "ArrowRight"', 'e.key === "Home"', 'e.key === "End"',
                   "chips[next].focus()", 'key === "s"', '"ArrowUp"',
                   "e.isComposing", 'e.key === "Escape"', "lastFocused.focus()"):
        assert needle in js, needle
    assert "키보드만으로 전부 조작 가능" in html


def test_overlay_etag_304_contract_not_auto_called():
    js = read(UI / "overlay.js")
    assert "createEtagFetcher" in js and '"If-None-Match"' in js
    assert "res.status === 304" in js and '"not-modified"' in js
    # 자동 호출/폴링 없음: refresh 호출처는 정의뿐, setInterval 없음
    assert ".refresh(" not in js and "setInterval" not in js
    # 계약 함수 실제 실행: 200→ETag 저장, 304→캐시 유지, 오류→캐시 유지
    fn = re.search(r"function createEtagFetcher.*?\n}\n", js, re.S).group(0)
    script = fn + """
(async () => {
  const store = new Map(); const seen = [];
  const replies = [
    { status: 200, json: async () => ({ v: 1 }),
      headers: { get: (h) => h === "ETag" ? '"abc"' : null } },
    { status: 304, headers: { get: () => null } },
    { status: 500, headers: { get: () => null } },
  ];
  const f = createEtagFetcher({ url: "/x.json", store,
    fetchImpl: async (u, o) => { seen.push(o.headers); return replies.shift(); } });
  const r1 = await f.refresh(), r2 = await f.refresh(), r3 = await f.refresh();
  console.log(JSON.stringify({ seen, s: [r1.status, r2.status, r3.status],
    d2: r2.data, d3: r3.data, etag: store.get("/x.json") }));
})();"""
    out = subprocess.run(["node", "-e", script],
                         capture_output=True, text=True, check=True).stdout
    r = json.loads(out)
    assert r["seen"] == [{}, {"If-None-Match": '"abc"'}, {"If-None-Match": '"abc"'}]
    assert r["s"] == ["updated", "not-modified", "error"]
    assert r["d2"] == {"v": 1} and r["d3"] == {"v": 1} and r["etag"] == '"abc"'


def test_no_competitor_brand_no_globals_touch():
    for p in (LFG, PAGE, UI / "index.html", UI / "overlay.js", UI / "overlay.css"):
        t = read(p)
        for brand in ("op.gg", "lol.ps", "PS순", "MetaTFT", "lolchess"):
            assert brand.lower() not in t.lower(), (p, brand)
    assert "globals.css" not in read(LFG)  # 인라인/컴포넌트 내 스타일만
    assert "<style>{LFG_CSS}</style>" in read(LFG)
