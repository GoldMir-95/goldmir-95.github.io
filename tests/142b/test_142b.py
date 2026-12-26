"""142-B Next 실조립 검증: 껍데기(56px·검색·푸터 OptOut)·홈·미션·TFT·LoL·404 정적 계약.
데이터는 props 주입 계약이라 수치 하드코딩이 없어야 한다."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app" / "src" / "app"


def read(rel):
    return (APP / rel).read_text(encoding="utf-8")


def test_shell_56px_search_footer_optout():
    shell = read("_shell.tsx")
    assert "height: 56" in shell
    for needle in ("HeaderSwitcher", "GlobalSearchModal", "AnalyticsOptOutToggle",
                   "ReportModal", "onZeroResult", "../components/HeaderSwitcher", "../lib/hub-theme-tokens"):
        assert needle in shell, needle
    layout = read("layout.tsx")
    assert "<Shell>" in layout and "buildOgMetadata" in layout and 'lang="ko"' in layout


def test_home_routine_pinned_four_sections():
    home = read("page.tsx")
    for section in ("routine-bar", "pinned", "hubs", "guides", "coupons", "tools"):
        assert f'data-section="{section}"' in home, section
    assert "slice(0, 6)" in home  # 루틴바 최대 6개
    assert "EmptyState" in home  # 0건 준비중+공식 출처


def test_mission_four_stages_metadata_howto():
    page = read("silver-palace/missions/[slug]/page.tsx")
    for stage, title in ((1, "임무 개요"), (2, "준비물·조건"), (3, "단계별 공략"), (4, "보상·다음 임무")):
        assert f"step={{{stage}}}" in page and title in page, (stage, title)
    assert "export async function generateMetadata" in page
    assert '"@type": "HowTo"' in page and "HowToStep" in page
    assert "application/ld+json" in page
    assert "EmptyState" in page and "officialSourceUrl" in page


def test_tft_dense_table_and_pivot():
    page = read("tft/page.tsx")
    assert "<table" in page and "tabular-nums" in page and 'padding: "6px 8px"' in page
    for pivot in ('"deck"', '"trait"', '"cost"'):
        assert pivot in page, pivot
    assert "aria-current" in page and "EmptyState" in page


def test_lol_mode_3pick_on_top():
    page = read("lol/page.tsx")
    for mode in ('"rift"', '"aram"', '"arena"'):
        assert mode in page, mode
    # 3택이 챔피언 목록/빈 상태보다 먼저 나온다
    assert page.index('data-section="mode-3pick"') < page.index("<EmptyState")
    assert "aria-current" in page


def test_not_found_cta():
    page = read("not-found.tsx")
    assert "404" in page
    for href in ('"/"', '"/tft"', '"/silver-palace"', '"/lol"'):
        assert href in page, href


def test_no_hardcoded_domain_or_api():
    for p in APP.rglob("*.tsx"):
        if "lfg" in p.parts or "profile" in p.parts:
            continue  # 145-B 소유
        text = p.read_text(encoding="utf-8")
        assert "github.io" not in text, p
        assert "/api/" not in text, p  # api/** 는 피클 영역, 콜백 계약만
