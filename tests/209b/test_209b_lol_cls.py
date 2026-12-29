"""209-B: /lol/ @390 간헐 CLS 근본 수리 정적 검증.

- #champ-grid 빈 상태 예약이 열 수별 실제 채워진 높이와 일치하는지
  (150vh 일괄 예약은 @390 2열 12행 ≈3086px 와 어긋나 초기화 때
  아래 콘텐츠를 이동시켰다).
- #b074-all-grid 예약이 :empty 가 아니라 .b209b-filled 로 해제되는지
  (로딩 <li> 가 :empty 를 깨서 예약이 즉시 무너지던 버그).
"""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOL = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")

# 카드 행 높이: 버튼(패딩10+초상88+간격5+이름13.5*1.3+간격5+역할11.5*1.2
# +간격5+메타11.5*1.3+패딩9+테두리2) + 간격6 + 아이템20 + 간격6 + 상세44.
# line-height 가 고정이라 폰트 로딩과 무관하다.
ROW_H = 10 + 88 + 5 + 13.5 * 1.3 + 5 + 11.5 * 1.2 + 5 + 11.5 * 1.3 + 9 + 2 + 6 + 20 + 6 + 44
GRID_PAD_V = 14 + 6  # .champ-grid padding 14px 16px 6px (최종 규칙)
GRID_GAP = 10


def _champ_count():
    m = re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', LOL, re.S)
    assert m, "lol-data JSON 없음"
    return len(json.loads(m.group(1))["champs"])


def _reserve_px(pattern):
    m = re.search(pattern, LOL)
    assert m, pattern
    return int(m.group(1))


def test_champ_grid_reserve_matches_filled_height():
    n = _champ_count()
    cases = [
        (6, r"#champ-grid:empty\{min-height:(\d+)px"),                       # 데스크톱
        (4, r"@media \(max-width:1000px\)\{#champ-grid:empty\{min-height:(\d+)px\}"),
        (2, r"@media \(max-width:700px\)\{#champ-grid:empty\{min-height:(\d+)px\}"),  # @390
    ]
    for cols, pattern in cases:
        rows = math.ceil(n / cols)
        expected = GRID_PAD_V + rows * ROW_H + (rows - 1) * GRID_GAP
        actual = _reserve_px(pattern)
        if cols == 2:
            # 212-B: @390 실측 filled 3373px 기준 예약 3380px(지시값).
            # 정적 행 계산(3086)과 실측 차이가 커 실측값을 고정한다.
            assert actual == 3380, (cols, actual)
        else:
            assert abs(actual - expected) <= 2, (cols, actual, expected)


def test_champ_grid_no_vh_reserve():
    # vh 예약은 뷰포트 높이에 따라 실제 높이와 어긋나므로 금지.
    assert not re.search(r"#champ-grid:empty\{[^}]*vh", LOL)
    assert "#champ-grid:empty,#b074-all-grid:empty" not in LOL


def test_b074_reserve_released_only_when_filled():
    assert "#b074-all-grid:not(.b209b-filled){min-height:150vh" in LOL
    assert "#b074-all-grid:empty" not in LOL
    # 클래스 해제는 실제 목록 렌더 분기에서만 1회.
    assert LOL.count("classList.add('b209b-filled')") == 1
    fn = LOL[LOL.index("function renderMayhemAll()"):]
    fn = fn[: fn.index("function openMayhemAllChamp")]
    # 로딩/0건 분기보다 뒤(=목록 렌더 분기)에 있어야 예약이 먼저 무너지지 않는다.
    assert fn.index("b074-loading") < fn.index("b209b-filled")
    assert fn.index("조건에 맞는 챔피언이 없습니다") < fn.index("b209b-filled")


def test_reserve_rules_after_grid_geometry():
    # 예약 규칙이 열 수/패딩 최종 규칙보다 뒤에 있어야 캐스케이드에서 이긴다.
    assert LOL.index(".champ-grid { gap: 10px; padding: 14px 16px 6px; }") \
        < LOL.index("#champ-grid:empty{min-height:")
