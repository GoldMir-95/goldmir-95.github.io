import pathlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def read(p): return (ROOT/p).read_text()
def test_219b_calendar():
    cal=read('site/extra/calendar/index.html')
    assert 'PJ2KEBRAYSRM 코드 만료됨' in cal and '2026-12-30 00:00 KST 기준 만료' in cal
    assert '2026-12-31까지 유효했고 2027-01-01 00:00 KST부터 만료' in cal  # 205-A 10M1NTRNR 만료 전환 후 표기
def test_219b_search_arc():
    s=read('site/static/js/search.js')
    assert 'isArcEntry' in s and '"ARC 레이더스"' in s and '"arc", "tool"' in s
    a=read('site/static/js/nexa-175-176b.js')
    assert 'r.type === "arc"' in a and 'entry.game === game' in a
def test_219b_maple():
    m=read('site/extra/maplestory/index.html')
    assert 'sum-id90' in m and '/ 90개' in m and 'rt-dday' in m
    assert '목요일 00:00 KST' in m and 'sf-014-badge' in m and '0~14성 공식 문서 미확인' in m
    for k in ('nexa:maple:boss','nexa:maple:sf','nexa:maple:routine'):
        assert k in m  # 기존 localStorage 키 유지
def test_219b_wuwa():
    w=read('site/extra/wuwa/index.html')
    assert 'calcPity219' in w and 'pity-out' in w and 'WUTHERINGGIFT' in w
