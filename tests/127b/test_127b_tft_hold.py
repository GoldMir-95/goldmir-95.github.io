import pathlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
def test_127b():
    s=(ROOT/'site/extra/tft/index.html').read_text(encoding='utf-8')
    assert r"if(this.parentNode)this.parentNode.classList.add(\'is-broken\')" in s
    assert "this.alt='';this.parentNode" not in s
    assert 'html[data-nxs-game="tft"] .nx-card.tft-tablecard{' in s
    assert '.bcell .dg-items .ico{width:13px;height:13px' in s
    assert '.bcell .dg-items .ico{width:11px;height:11px}' in s
    assert '"win"' in s  # 126-A 1등 지표 연동
if __name__=='__main__':
    test_127b(); print('127b ok')
