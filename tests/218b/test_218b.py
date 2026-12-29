import pathlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def read(p): return (ROOT/p).read_text()
def test_218b():
    assert '방패' not in read('site/static/js/nexa-132b.js')
    arc=read('site/extra/arc-raiders/index.html')
    assert '2.11.0' not in arc and '2.12.0' in arc
    assert 'own-miss-fold{flex:1 1 100%' in arc
    assert '공식 한글명 미확인' in arc
    lol=read('site/extra/lol/index.html')
    assert 'data-live-tier-src="{{BASE}}/lol/champion-live-tier.json"' in lol
    assert '#d068-anchor-pick{min-height:420px' in lol
    maple=read('site/extra/maplestory/index.html')
    assert '1.2.422(5)' in maple and '월드 기준 1일 7회' in maple
    assert 'nexa:maple:routine:meta' in maple
