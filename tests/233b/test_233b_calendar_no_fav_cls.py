"""233-B: 캘린더 즐겨찾기 없음 상태 카드 붕괴 CLS 방지 + 228b 가드."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
CAL = (ROOT / "site/extra/calendar/index.html").read_text(encoding="utf-8")
CODES_TEST = (ROOT / "tests/228b/test_codes_quick_filter_copy.py").read_text(encoding="utf-8")

def test_no_fav_prepaint_collapse():
    # 즐겨찾기 없을 때 최종 상태(.of-empty -> :has display:none)와 같은 표식을 페인트 전에 넣는다
    assert "233-B: 즐겨찾기 없으면" in CAL
    assert """_row2.innerHTML='<p class="of-empty" aria-hidden="true"></p>'""" in CAL
    assert ".of-mygames:has(.of-empty) { display: none; }" in CAL

def test_fav_reserve_kept():
    assert "e230-reserve" in CAL and "e230-fav" in CAL

def test_228b_pytest_guard():
    assert 'if __name__ == "__main__":' in CODES_TEST
    assert "def test_codes_quick_filter_copy():" in CODES_TEST
    assert "\nsys.exit(" not in CODES_TEST
