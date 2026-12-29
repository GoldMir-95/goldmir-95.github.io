"""202-B 묶음2 P0 디테일 3종 회귀 테스트 (정적 계약).

① TFT 추천 카드 → 덱 행 스크롤·아코디언 펼침 + 유닛·아이템 호버 툴팁
② ARC 상단 비교표/하단 연사·탄창 카드 역할 분리 + 모바일 검색 플레이스홀더
③ /codes/ .dday 배지 높이(verify_ux_standards) + 홈 상단 탐색 다이어트
실측(390/1280, verify_ux_standards UX_STANDARDS_OK)은 작업 보고 참조.
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
tft = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
arc = (ROOT / "site/extra/arc-raiders/index.html").read_text(encoding="utf-8")
nx166 = (ROOT / "site/static/js/nexa-166-167b.js").read_text(encoding="utf-8")
css132 = (ROOT / "site/static/css/nexa-132b.css").read_text(encoding="utf-8")
home = (ROOT / "site/static/css/nexa-home-dark.css").read_text(encoding="utf-8")


def test_tft_rec_card_goto_deck_row():
    assert "function gotoDeckRow(id)" in tft
    assert "setTab('decks')" in tft and "setSubTab('decks', 'tier')" in tft
    assert "state.expanded[id] = true" in tft
    assert "scrollIntoView({ behavior: 'smooth', block: 'start' })" in tft
    assert "is-flash" in tft
    for attr in ("data-m1a-deck", "data-b070-rec", "data-b071-deck",
                 "data-b071-cdeck", "data-b072-pdeck", "data-b072-adeck"):
        assert f"gotoDeckRow(b.getAttribute('{attr}'))" in tft, attr
    # 보유 재료 초기 렌더 (추천 카드 도달 가능)
    assert "b069RenderShelf(); b069RenderInv();" in tft


def test_tft_unit_item_hover_tooltip():
    assert ".dk-unit[data-tip]::after" in tft and ".dk-item[data-tip]::after" in tft
    assert "content:attr(data-tip)" in tft
    assert ".dk-unit[data-tip]:hover::after" in tft
    assert ".dk-item[data-tip]:focus-visible::after" in tft
    assert "'\" data-tip=\"'" in tft  # 유닛
    assert 'data-tip="' in tft


def test_arc_role_split_and_placeholder():
    # 하단 카드: 티어 배지·피해·사거리 제거, 연사·탄창만
    assert "nx166-tbadge" not in nx166.split("function arcHtml")[1].split("function hydrate")[0]
    assert "무기 연사 · 탄창" in nx166
    assert "티어·피해·사거리는 위 비교표" in nx166
    assert "esc(w.mag)" in nx166 and "w.rpm" in nx166 and "w.dps" in nx166
    # 상단 비교표 역할 유지
    assert "무기 티어 · 비교표" in arc
    # 모바일 플레이스홀더 말줄임 해소: 짧은 문구 + 예시는 title/aria-label
    assert 'placeholder="무기·초성 검색"' in arc
    assert 'title="예: 케틀, 앤빌, ㅇㅂ, anvil"' in arc
    assert "flex: 1 1 124px" in arc
    # CLS 예약값 동기화 (228→218)
    assert "[data-nx166-slot] { min-height: 218px; }" in arc


def test_codes_badge_single_line_height():
    # .dday에 44px 터치 강제 금지 (비인터랙티브 배지, 높이>32 줄바꿈 판정)
    assert '.dday{min-height:44px}' not in css132
    assert 'html[data-nxs-game="codes"] .dday{min-height:0' in css132
    assert 'html[data-nxs-game="codes"] .chip{min-height:44px}' in css132


def test_home_top_explore_diet():
    assert 'body[data-page="hub"] .nh-jump a' in home
    assert "border: 0; background: transparent" in home
    assert 'body[data-page="hub"] .nh-tabs [role="tab"] small { display: none; }' in home
