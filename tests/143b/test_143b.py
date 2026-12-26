"""143-B 검증: ReportModal(2필드·PII·중복방지·Esc/포커스트랩), og 누락 0, 가이드 UI."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app" / "src" / "app"
COMP = ROOT / "nextjs-app" / "src" / "components"


def test_report_modal_two_fields_pii_dedup_focus():
    text = (COMP / "ReportModal.tsx").read_text(encoding="utf-8")
    assert text.count("aria-label=\"제보 제목\"") + text.count("aria-label=\"제보 내용\"") == 2  # 제목·내용 2필드
    for needle in ("PII_RE", "report-pii-warning", 'role="alert"',
                   "lastSentRef", "submitting",  # 중복 방지
                   '"Escape"', "포커스 트랩", "shiftKey",  # Esc/포커스트랩
                   'aria-modal="true"', "restoreFocusRef"):
        assert needle in text, needle
    assert "/api/" not in text  # 전송은 onSubmit 콜백 계약


def test_og_missing_zero():
    # 소유 라우트(lfg/profile 제외)마다 metadata + opengraph-image(또는 루트 폴백)가 있어야 한다
    routes = {
        "": "page.tsx",
        "tft": "tft/page.tsx",
        "lol": "lol/page.tsx",
        "silver-palace/missions/[slug]": "silver-palace/missions/[slug]/page.tsx",
        "guide/[slug]": "guide/[slug]/page.tsx",
    }
    for route, page_rel in routes.items():
        page = (APP / page_rel).read_text(encoding="utf-8")
        assert "buildOgMetadata" in page, page_rel
        assert ("generateMetadata" in page or "export const metadata" in page), page_rel
        og = APP / route / "opengraph-image.tsx" if route else APP / "opengraph-image.tsx"
        assert og.exists(), og
        og_text = og.read_text(encoding="utf-8")
        assert "makeOgImage" in og_text and "ogSize" in og_text and "alt" in og_text, og
    gen = (APP / "_og.tsx").read_text(encoding="utf-8")
    assert "1200" in gen and "630" in gen and "clampOg" in gen
    assert "github.io" not in gen


def test_guide_progress_sticky_toc_calculator():
    ui = (APP / "guide" / "_guide-ui.tsx").read_text(encoding="utf-8")
    for needle in ("ReadingProgress", "IntersectionObserver", 'position: "sticky"',
                   "aria-current", "GuideCalculatorCard", "관련 계산기"):
        assert needle in ui, needle
    page = (APP / "guide" / "[slug]" / "page.tsx").read_text(encoding="utf-8")
    assert "GuideUi" in page and "generateMetadata" in page and "EmptyState" in page
    assert "scrollMarginTop" in page  # sticky 목차 아래 앵커 가림 방지
