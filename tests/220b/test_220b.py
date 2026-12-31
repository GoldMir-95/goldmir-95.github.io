import pathlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def read(p): return (ROOT/p).read_text()
def test_220b_codes():
    c=read('site/extra/codes/index.html')
    assert c.count('2026-12-30 만료됨')>=2
    assert '12-29 만료 표기' not in c
    assert '10M1NTRNR(12월 31일까지 표기)' in c and '2027-01-01 00:00 KST 만료 처리됐습니다' in c  # 205-A 만료 전환 후 표기
def test_220b_maple():
    m=read('site/extra/maplestory/index.html')
    assert 'sf-safeguard' in m and 'nexa:maple:boss:v1' not in m
    assert 'sum-id90' in m and 'rt-dday' in m and 'sf-014-badge' in m
def test_220b_wuwa():
    w=read('site/extra/wuwa/index.html')
    assert 'codeDeadline220' in w and '미공지 표기' in w and 'calcPity219' in w
def test_220b_search_arc():
    s=read('site/static/js/search.js')
    assert 'isArcEntry' in s and '"ARC 레이더스"' in s
