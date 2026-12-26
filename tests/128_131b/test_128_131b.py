import pathlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def read(p): return (ROOT/p).read_text()
def test_128b_lol():
    s=read('site/extra/lol/index.html'); assert '128-B 3초 스캔' in s and 'min-height:44px' in s
def test_128b_silver():
    s=read('site/extra/silver-palace/index.html'); assert '#tab-search .search-card{position:sticky' in s
def test_130b_codes():
    s=read('site/extra/codes/index.html'); assert '130-B 재방문 루프' in s and 'tabular-nums' in s
def test_129_131_doc():
    s=read('docs/129b-131b-shell-and-ugc-design.md')
    assert 'nexa:analytics:optout' in s and '운영 화면에 노출하지 않는다' in s
if __name__=='__main__':
    for f in [test_128b_lol,test_128b_silver,test_130b_codes,test_129_131_doc]: f()
    print('128_131b 4/4')
