"""151-B 검증: 헤더 로그인 버튼/소셜 모달(준비 상태 정직 표기),
/profile 게이머 명함(UID 복사·주력 4개·추천 파티·공개 토글),
한줄 팁 localStorage 실배선. 명함/팁 게이트 기본 OFF = DOM 0."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app" / "src" / "app"
COMP = ROOT / "nextjs-app" / "src" / "components"

CHANGED = [
    COMP / "LoginButton.tsx",
    COMP / "GamerCard.tsx",
    COMP / "MinimalTipsSection.tsx",
    APP / "layout.tsx",
    APP / "profile" / "page.tsx",
    APP / "tft" / "page.tsx",
    APP / "lol" / "page.tsx",
]


def read(p):
    return p.read_text(encoding="utf-8")


def test_login_button_modal_honest_preparing():
    text = read(COMP / "LoginButton.tsx")
    for needle in (
        # 제공자 버튼 UI 계약
        "LOGIN_PROVIDERS", '"google"', '"discord"', '"kakao"',
        "로 계속하기", "준비 중",
        # 가짜 로그인 성공 금지: 미연동이면 준비 상태만 알린다
        "아직 연결되지 않았어요", "가짜 로그인 성공 금지",
        "onProviderSelect",
        # 비로그인 무료 유지 명시
        "로그인 없이도 검색과 도구는 100% 무료",
        # 모달 a11y (ReportModal 패턴 계승)
        'role="dialog"', 'aria-modal="true"',
        "aria-labelledby={titleId}", "aria-describedby={descId}",
        'document.addEventListener("keydown", onKey, true)',
        '"Escape"', "포커스 탈출", "isConnected",
        'document.body.style.overflow = "hidden"',
        'aria-live="polite"',
        # 게이트 DOM 0 + 헤더 우측 고정/예약
        "enabled = true", "if (!enabled) return null",
        'position: "fixed"', "right: 12",
        '[data-component="SiteHeader"]{padding-right:96px!important}',
        "minHeight: 44",
    ):
        assert needle in text, needle
    # 가짜 세션/성공 문구·서버 직접 호출 없음
    for banned in ("로그인됐어요", "환영합니다", "localStorage", "/api/", "fetch("):
        assert banned not in text, banned
    # layout 실배선
    layout = read(APP / "layout.tsx")
    assert 'import { LoginButton } from "../components/LoginButton"' in layout
    assert "<LoginButton />" in layout


def test_gamer_card_gate_default_off_and_features():
    text = read(COMP / "GamerCard.tsx")
    for needle in (
        # 게이트 기본 OFF: 내부 미마운트(DOM 0 + localStorage 접근 없음)
        "enabled = false", "if (!enabled) return null",
        "return <GamerCardInner",
        # 주력 게임 최대 4개
        "MAIN_GAMES_MAX = 4", "주력 게임은 최대",
        "aria-pressed={card.mainGames.includes(g.slug)}",
        # UID 원클릭 복사 + 실패 안내
        "navigator.clipboard.writeText", "UID 복사", "복사에 실패했어요",
        # 보유 캐릭터 기반 추천 파티 연동(주입 매칭 + 파티 모집 링크 폴백)
        "matchRecommendedParties", "needsCharacters",
        "보유 캐릭터와 맞아요", "/lfg/?game=${slug}",
        # 공개 프로필 토글: 켜졌을 때만 공유 링크, 꺼지면 기기 내 저장만
        'role="switch"', "aria-checked={card.publicProfile}",
        "encodeSharedCard", "decodeSharedCard",
        "if (!card.publicProfile) return \"\"",
        "공개가 꺼져 있어 명함은 이 기기에만 있어요",
        "서버에 올라가지 않아요",
        # 로컬 저장 + PII 차단
        '"nexa:gamer-card:v1"', "PII_RE",
        'aria-live="polite"',
    ):
        assert needle in text, needle
    assert "/api/" not in text and "fetch(" not in text
    # profile 페이지 배선은 기본값(게이트 OFF) 그대로 마운트
    page = read(APP / "profile" / "page.tsx")
    assert 'import { GamerCard } from "../../components/GamerCard"' in page
    assert "<GamerCard />" in page
    assert "<GamerCard enabled" not in page.replace(
        "켤 때는 <GamerCard enabled />", "")


def test_local_tips_wiring_gate_default_off():
    text = read(COMP / "MinimalTipsSection.tsx")
    for needle in (
        # 기존 계약 유지: 120자·낙관 업데이트·롤백·신고
        "TIP_MAX_LEN = 120", "낙관 업데이트", "롤백",
        "도움이 됐어요", "신고가 접수됐어요",
        "if (!enabled || !ugcEnabledGames.includes(game)) return null;",
        # 151-B 로컬 실배선: 기본 빈 목록 = 전 게임 DOM 0
        "export function LocalMinimalTips",
        "ugcEnabledGames = []",
        "if (!enabled || !ugcEnabledGames.includes(game)) return null;\n"
        "  return <LocalMinimalTipsInner",
        '"nexa:tips:v1:"', "loadLocalTips",
        "팁은 이 기기에만 저장돼요. 서버 공개는 준비 중입니다.",
        # 새로고침 후 중복 방지 시드 + 임시 id 교체
        "initialHelpedIds", "initialReportedIds",
        "typeof savedId === \"string\"",
    ):
        assert needle in text, needle
    assert "/api/" not in text and "fetch(" not in text
    # 게임 허브 페이지 실배선(목록 미주입 = 게이트 닫힘 상태로 마운트)
    for page_name, game in (("tft", "tft"), ("lol", "lol")):
        page = read(APP / page_name / "page.tsx")
        assert "LocalMinimalTips" in page
        assert f'<LocalMinimalTips game="{game}" />' in page
        assert "ugcEnabledGames=" not in page  # 통과 전 목록 주입 금지


def test_no_competitor_kpi_or_sales_copy():
    # 경쟁 브랜드 전면 표기·게이트 수치·판매 요소가 변경 파일에 없어야 한다
    banned = ("lol.ps", "OP.GG", "op.gg", "PS순", "15%",
              "프리미엄", "유료", "결제", "구독", "광고")
    for path in CHANGED:
        text = read(path)
        for word in banned:
            assert word not in text, (path, word)
        assert not re.search(r"(?<![\d.])200(?![\d])", text), path


def test_docs_contract():
    doc = read(ROOT / "docs" / "151b-login-gamercard-tips.md")
    for needle in ("LoginButton", "GamerCard", "LocalMinimalTips",
                   "DOM 0", "준비 중", "_shell"):
        assert needle in doc, needle


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("151b all passed")
