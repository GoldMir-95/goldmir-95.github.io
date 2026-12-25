import pathlib, re, json
h = pathlib.Path('site/extra/tft/index.html').read_text()
def test_no_absolute_caption():
    # 126-B 긴급: 이름 캡션이 초상화 위에 겹치지 않도록 흐름 배치
    assert '.bcell .dg-cap{position:static' in h
    assert 'flex-direction:column' in h
def test_board_items_star_cost():
    assert 'dg-items' in h and 'dg-star' in h and 'cost-' in h
    assert ".slice(0, 3)" in h
def test_win_only_when_data():
    assert 'd.stats.win ?' in h  # 데이터 없으면 표시 안 함(날조 금지)
    d = json.loads(re.search(r'id="tft-data"[^>]*>(.*?)</script>', h, re.S).group(1))
    assert all('win' not in deck['stats'] or deck['stats']['win'] for deck in d['decks'])
def test_board_positions_unique():
    d = json.loads(re.search(r'id="tft-data"[^>]*>(.*?)</script>', h, re.S).group(1))
    for deck in d['decks']:
        pos = [u['pos'] for u in deck['units'] if u.get('pos')]
        assert len(pos) == len(set(pos)), deck['name']
        for x in pos:
            r, c = map(int, x.split('-')); assert 0 <= r < 4 and 0 <= c < 7
