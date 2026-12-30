"""226-B 홈 CLS 예약 회귀: 스트립 예약 정확화 + 헤더 배지 폭 예약.

실측(223-A): /ko/ 1280 CLS 0.0569 (SECTION#games·NAV), 390 0.00385.
메이플·명조·검색은 225-B PR #396이 선점해 이 사이클 델타는 홈 CLS뿐이다.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_226b_strip_reserve_matches_occupied_height():
    css = read("site/static/css/nexa-home-dark.css")
    # 데스크톱: 점프바 padding-bottom 4 + 스트립 margin-top 8 + 높이 44 = 56
    # (아래 margin은 #games margin-top과 붕괴) + nostrip 해제 조건 없음
    assert "padding-bottom: 56px" in css
    assert '.nh-home:not(:has(>.nx138-routine))>.nh-jump' in css
    assert "@media (min-width: 641px)" in css
    # 모바일 예약 짝(190-B) 불변
    assert "padding-bottom: 52px" in css


def test_226b_nav_badge_width_reserved():
    css = read("site/static/css/nexa-home-dark.css")
    assert ".nh-nav-badge { min-width: 78px" in css
    assert ".nh-nav-badge[hidden]" in css
    assert "visibility: hidden" in css
    # 모바일에선 배지 자체가 숨김(기존 규칙 유지)
    assert "@media (max-width: 760px) { body[data-page=\"hub\"] .nh-nav-badge { display: none; } }" in css


def test_226b_existing_reserves_unchanged():
    css172 = read("site/static/css/nexa-172b.css")
    assert "min-height:100px" in css172  # pinned 모바일
    assert "min-height:104px" in css172  # pinned 데스크톱
    home = read("site/static/css/nexa-home-dark.css")
    assert "aspect-ratio: 16 / 9" in home


def test_226b_forbidden_files_untouched():
    try:
        subprocess.run(["git", "rev-parse", "94242eb"], cwd=ROOT,
                       check=True, capture_output=True)
    except Exception:
        import pytest
        pytest.skip("기준 커밋 없음(얕은 클론)")
    out = subprocess.run(
        ["git", "diff", "--name-only", "94242eb", "--"],
        cwd=ROOT, check=True, capture_output=True, text=True).stdout
    changed = [line.strip() for line in out.splitlines() if line.strip()]
    forbidden = (
        "site/extra/maplestory/", "site/extra/wuwa/", "site/static/js/search.js",
        "site/static/js/nexa-shared-data.js", "site/extra/lol/",
        "site/extra/tft/", "site/extra/calendar/", "site/extra/arc-raiders/",
        "dist/", "data/", "scripts/", ".github/workflows/",
    )
    bad = [p for p in changed if p.startswith(forbidden)]
    assert not bad, f"금지 파일 수정: {bad}"
