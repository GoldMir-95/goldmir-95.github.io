import pathlib, re
R=pathlib.Path(__file__).resolve().parents[2]
css=(R/'site/static/css/nexa-home-dark.css').read_text()
assert 'min-height: 32px !important; }\n}\n\n/* ------------------------------------------------------------- 본문 셸' not in css
assert css.count('44px')>=3
assert '.nh-tabs [role="tab"] { height: 30px' not in css
codes=(R/'site/extra/codes/index.html').read_text()
assert '194-B: 복사하면 사용 기록(nexa:codes:used)에 영속 저장' in codes
assert 'setUsedState(copyId, true)' in codes
hub=(R/'site/static/js/hub.js').read_text()
assert 'data-home-codes-badge' in hub and 'nexa:codes:used' in hub
print('194b ok')
