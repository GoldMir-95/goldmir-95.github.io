"""226-C 홈 1280 CLS 수리 회귀: 루틴 스트립 예약 정확화 + 헤더 리딤 배지 슬롯 폭 예약.

실측(로컬 dist, Playwright 390/1280 × 5회, 3.5s 대기):
  전   : / 1280 0.0569 · /ko/ 1280 0.05546 · 390 0.00385
         (SECTION#games 4px + NAV#nh-nav 86px shift)
  후   : / 1280 0 · /ko/ 1280 최대 0.00153 · 390 0
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOME = (ROOT / "site/static/css/nexa-home-dark.css").read_text(encoding="utf-8")
CSS132 = (ROOT / "site/static/css/nexa-132b.css").read_text(encoding="utf-8")
STYLE = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")


def test_226c_strip_reserve_matches_occupied_height():
    # 모바일: 점프바 pb 0 + 스트립 mt 4 + 44 + 게임 섹션 mt 8 = 48
    assert 'body[data-page="hub"] .nh-home:not(:has(>.nx138-routine)):not(.nx138-nostrip)>.nh-jump { padding-bottom: 48px; }' in HOME
    # 데스크톱: 점프바 pb 4 + 스트립 mt 8 + 44 + 게임 섹션 mt 12 = 56
    i = HOME.index("@media (min-width: 641px)")
    block = HOME[i:HOME.index("}", HOME.index("padding-bottom: 56px", i))]
    assert "padding-bottom: 56px" in block
    # 179b 회귀 테스트가 기대는 132b 기본 예약(60px)은 그대로 둔다(홈 다크 CSS가 덮는다)
    assert ".nh-home:not(:has(>.nx138-routine)):not(.nx138-nostrip)>.nh-jump{padding-bottom:60px}" in CSS132


def test_226c_nav_badge_slot_reserved_against_global_hidden_rule():
    # style.css 전역 [hidden]{display:none!important}를 이겨야 숨김 배지가 자리를 잡는다
    assert "[hidden] { display: none !important; }" in STYLE
    assert 'body[data-page="hub"] .nh-nav .nh-nav-badge[hidden] { display: inline-flex !important; visibility: hidden; }' in HOME
    # 상태별 배지 폭 78px('미사용 14')~105px('모두 사용 완료')를 덮는 고정 최소 폭
    assert 'body[data-page="hub"] .nh-nav-badge { box-sizing: border-box; min-width: 108px; justify-content: center; }' in HOME
    # 760px 이하 기존 숨김 규칙 유지
    assert '@media (max-width: 760px) { body[data-page="hub"] .nh-nav-badge { display: none; } }' in HOME
