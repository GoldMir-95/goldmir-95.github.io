import json, pathlib, re
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(p): return (ROOT/p).read_text(encoding='utf-8')

def test_solo_badge_default_and_optin():
    js = read('site/static/js/lol-solo.js')
    assert 'sampleBadgeOf(c) + liveTierBadge(c)' in js  # 기본 티어순 챔피언 셀
    assert 'data-live-tier-src' in js and '__TIERQ_LIVE_TIER_SRC__' in js
    assert '미주입 시 fetch 0건' in js
    assert 'isLowSample(live)' in js

def test_scores_optin():
    js = read('site/static/js/tool-pages.js')
    assert 'data-scores-src' in js or 'scoresSrc' in js
    assert '__TIERQ_LOL_SCORES__' in js
    assert 'scoreBasis' in js and '실측' in js

def test_cls_reserve():
    css = read('site/static/css/tool-pages.css')
    assert '[data-tool-content="lol-aram-augment-tier"] .tc-form { min-height: 132px' in css
    assert '.tc-aug-scroll { height: 440px; }' in css
    lol = read('site/extra/lol/index.html')
    assert '#slots.slots{min-height:224px' in lol
    assert '.cmp-top{min-height:96px' in lol

def test_arc_ko_82():
    hub = read('site/extra/arc-raiders/index.html')
    assert '방패' not in hub
    for name in ['경량 실드','준중량 실드','중량 실드','노획 마크 1','전투 마크 3(공격형)','와스프','마트리아크','확장형 총열 II','소음기 II']:
        assert name in hub, name
    data = json.loads(read('data/games/arc-raiders/loadout-compare-v2.json'))
    total = len(data['weapons'])+len(data['arc_enemies'])+len(data['maps'])
    for cat in ['augments','shields','parts']:
        total += len(data['catalogs'][cat])
    assert total == 82, total
    # 허브 ko 필드: 무기26+ARC26+맵7 + 증강10+실드3
    assert hub.count('"ko":"') >= 59
    assert hub.count("ko: '") >= 13

def test_arc_skills_slot_no_fetch():
    hub = read('site/extra/arc-raiders/index.html')
    assert 'data-arc-skills-slot' in hub
    assert 'data-skills-src' in hub  # 설명 문구에만, 실제 fetch 없음
    assert "fetch(" not in hub.split('data-arc-skills-slot')[1].split('</section>')[0]

def test_arc_skill_planner_q3():
    hub = read('site/extra/arc-raiders/index.html')
    assert 'data-skills-src="{{BASE}}/arc-raiders/skill-tree.json"' in hub
    assert 'tierq:arc-skills:v1' in hub
    assert '리셋 비용' in hub and 'coins_per_point' in hub
    assert '#skills=' in hub
    assert '맵별 추출 가이드' in hub
