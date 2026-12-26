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
    # 126-D: 431–1180px 보드 이름 2줄 줄바꿈(768 ellipsis 해소) · 7코스트(스미치) 테두리
    assert '@media (min-width:431px) and (max-width:1180px)' in s
    assert '.bcell .dg-cap{white-space:normal;overflow-wrap:anywhere' in s
    assert '.ico.cost-7{border-color:#e879f9}' in s and '.bcell.cost-7{border-color:#e879f9}' in s
    assert "cost === 7 ? ' cost-7'" in s
if __name__=='__main__':
    test_127b(); print('127b ok')
