"""150-B 검증: og 핵심1줄 헬퍼, 제보 모달 Esc/트랩/aria·draft 대기열,
한줄팁·LFG·제보 Feature Flag 비활성 DOM 0."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app" / "src" / "app"
COMP = ROOT / "nextjs-app" / "src" / "components"


def read(p):
    return p.read_text(encoding="utf-8")


def test_og_core_line_helper():
    og = read(APP / "_og.tsx")
    for needle in ("export function coreLine", "export function ogMetadata",
                   "OG_DESC_MAX", "OG_TITLE_MAX", "buildOgMetadata",
                   "clampOg(coreLine(", "핵심 1줄"):
        assert needle in og, needle
    # subtitle 도 clamp (기존 무제한 델타)
    assert "clampOg(coreLine(subtitle)" in og
    assert "github.io" not in og  # 도메인 하드코딩 금지
    # coreLine: 첫 줄만 + 장식 제거 + 첫 문장 규칙이 코드에 있어야 한다
    assert r"split(/\r?\n/)" in og and ".find(Boolean)" in og
    assert "{8,}?" in og  # 첫 문장 최소 길이 가드


def test_lfg_page_uses_og_helper_and_image():
    page = read(APP / "lfg" / "page.tsx")
    assert "ogMetadata({" in page and 'from "../_og"' in page
    img = APP / "lfg" / "opengraph-image.tsx"
    assert img.exists()
    text = read(img)
    assert "makeOgImage" in text and "ogSize" in text and "alt" in text


def test_report_modal_esc_trap_aria_draft_queue():
    text = read(COMP / "ReportModal.tsx")
    for needle in (
        # document 캡처 리스너: 포커스 밖에서도 Esc/트랩
        'document.addEventListener("keydown", onKey, true)',
        'document.removeEventListener("keydown", onKey, true)',
        '"Escape"', "포커스 탈출", "shiftKey",
        # aria 마감
        'role="dialog"', 'aria-modal="true"',
        "aria-labelledby={titleId}", "aria-describedby={descId}",
        "aria-invalid", "useId",
        # 스크롤 잠금·복원, 제출 중 닫기 차단
        'document.body.style.overflow = "hidden"',
        "isConnected", "submittingRef",
        # 시트 draft 대기열 계약
        'status: "draft"', "queuedAt", "context", "검수 대기열(draft)",
        # Feature Flag DOM 0
        "enabled = true", "if (!active) return null",
    ):
        assert needle in text, needle
    assert "/api/" not in text  # 전송은 onSubmit 콜백 계약 유지
    # 구 onKeyDown 래퍼 방식은 제거됐어야 한다
    assert "onKeyDown={onKeyDown}" not in text


def test_tips_gate_dom_zero():
    text = read(COMP / "MinimalTipsSection.tsx")
    assert "enabled = true" in text
    assert "if (!enabled || !ugcEnabledGames.includes(game)) return null;" in text


def test_lfg_gate_dom_zero_and_disabled_games_excluded():
    text = read(COMP / "LfgBoardClient.tsx")
    for needle in (
        "enabled?: boolean", "enabledGames?: string[]",
        # 비활성: 내부 미마운트(DOM 0)
        "if (!enabled || (enabledGames !== undefined && enabledGames.length === 0))",
        "return <LfgBoardInner",
        "if (games.length === 0) return null",
        # 부분 활성: 탭·글·모달 옵션·딥링크·즐겨찾기에서 비활성 게임 제외
        "LFG_GAMES.filter((g) => enabledGames.includes(g.slug))",
        '.filter((p) => gameSlugs.has(p.game))',
        'const tabs = ["", ...games.map((g) => g.slug)]',
        "games.some((x) => x.slug === g)",
        "favoriteGamesProp.filter((g) => gameSlugs.has(g))",
        "games={games}",
    ):
        assert needle in text, needle
    # 등록 모달 옵션은 게이트된 games 만 순회 (전 게임 LFG_GAMES 직접 순회 금지)
    modal = text.split("function CreateModal", 1)[1]
    assert "{games.map((g) => (" in modal
    assert "LFG_GAMES.map" not in modal
    # 보드 본문에서도 탭 외 전 게임 직접 순회 없음
    assert text.count("LFG_GAMES.map") == 0


def test_docs_contract():
    doc = read(ROOT / "docs" / "150b-og-report-gates.md")
    for needle in ("coreLine", "draft", "DOM 0", "오버레이"):
        assert needle in doc, needle
    # 소유권 밖 파일 언급은 안내로만 (실제 수정 아님은 git diff 로 확인)
    assert re.search(r"149-B", doc)
