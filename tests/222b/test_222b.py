import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(p): return (ROOT / p).read_text()

def test_222b_maple_multichar_90():
    m = read('site/extra/maplestory/index.html')
    assert 'id="other-id90"' in m and 'onOther90' in m and 'id90-note' in m
    assert 'other90: state.other90' in m  # 같은 nexa:maple:boss 키에 저장(하위 호환)
    assert "localStorage.setItem('nexa:maple:boss'" in m
    assert 'total90 = top.length + other90' in m
    assert '한도' in m and '초과' in m

def test_222b_wuwa_official_split():
    w = read('site/extra/wuwa/index.html')
    assert '공식 확정(Convene Details)' in w
    for token in ('0.8%', '1.8%', '80회 천장 확정', '50-50', '무기 100% 확정', '이월', '신규 공명자 50회 보장'):
        assert token in w, token
    assert '인게임/커뮤니티 기준(공식 공지 미기재)' in w
    assert '별의 소리 160개/회' in w and '소프트 천장 66회' in w
    assert '2027-01-14 09:59' in w and '2027-02-01 11:59' in w
    assert '안나 · 루시엘' in w and '집계 준비 중' in w

def test_222b_arc_ko_display():
    a = read('site/extra/arc-raiders/index.html')
    assert "Conditioning: '단련'" in a and "Mobility: '기동성'" in a and "Survival: '생존'" in a
    # n.ko 있으면 한글명(영문명), 없을 때만 미확인 배지
    assert "n.ko ? ' <small>(' + esc(n.name) + ')</small>'" in a
    assert '공식 한글명 미확인' in a
