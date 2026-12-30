"""230-B 묶음C: ARC 첫 행 top 압축 · TFT 추천 카드 잔여 다이어트 · codes 무수정 근거.

#401(228-B) 중복 대조: ARC 공유/390 아코디언, TFT 칩 다이어트, codes 퀵 필터는
#401이 이미 구현했으므로 여기서 다시 만들지 않는다. 이 테스트는 순수 델타만 고정한다.
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def test_arc_first_row_compression():
    arc = read("site/extra/arc-raiders/index.html")
    # 닫힌 own-miss-fold가 데스크톱에서 한 줄을 통째로 차지하지 않음 (802→≤790 핵심)
    assert "#owned-strip .own-miss-fold:not([open]) { flex: 0 1 auto; margin-left: auto; }" in arc
    # 펼치면 기존 100% 규칙 유지 (218-B 겹침 수리)
    assert ".own-miss-fold[open] { flex: 1 1 100%; margin-left: 0; }" in arc
    assert "own-miss-fold{flex:1 1 100%" in arc
    # 1280/390 여백 압축 블록
    assert "230-B: 첫 무기 행 top 802" in arc
    assert "#weapons-table > .nx-ch { padding-block: 10px; }" in arc
    assert "#weapons-table > .nx-ch { padding-block: 8px; }" in arc
    # 비교 바 겹침 0 유지: 고정 바·하단 예약은 건드리지 않음
    assert "#view-weapons { padding-bottom: 88px; }" in arc
    assert ".cmp-bar { position: fixed;" in arc
    # #401 공유 버튼은 기준선(c210706f)에 병합됨 — 중복 구현 없이 1회만 존재
    assert arc.count('class="arc-share228"') == 1
    assert arc.count("copyArcShare228") >= 1  # #401 기준선 구현 재사용


def test_tft_residual_diet():
    js = read("site/static/js/tierq-211b-tft.js")
    css = read("site/static/css/tierq-211b-tft.css")
    # 가이드 긴 설명 클램프 (전문은 덱 상세에 유지)
    assert js.count('class="tq230-guide-p"') == 3
    assert "아이템 순서" in js  # 211b 테스트 계약 유지
    assert "-webkit-line-clamp: 3" in css
    assert "-webkit-line-clamp: 2" in css
    # 잔여 긴 안내문 다이어트
    for gone in ("굵은 테두리 = 캐리", "별칭 검색 미연결 — 이름·초성 검색만 됩니다",
                 "검색 결과가 없어요", "이 재료와 겹치는 메타 덱이 없어요",
                 "개 더 보기", "상위 \" + TOP_N + \"개만 보기", "덱 상세 보기"):
        assert gone not in js, gone
    for kept in ("테두리 = 코스트", "굵은 테두리=캐리", "별칭 미연결 · 이름·초성만",
                 "겹치는 덱 없음", "종 모두 보기", "덱 상세</button>"):
        assert kept in js, kept
    # #401 칩 다이어트/공유는 기준선(c210706f)에 병합됨 — 230-B 델타와 공존
    assert "tq228-chip" in js
    assert "tq228-share" in css  # #401 공유 버튼 기준선 존재


def test_codes_no_delta_no_change():
    codes = read("site/extra/codes/index.html")
    # 퀵 필터/원클릭 복사는 기존 + #401 델타로 충분 — 230-B 표식을 넣지 않는다
    assert "230-B" not in codes
    assert "co-chip" in codes  # 기존 게임 퀵 필터 존재 확인
