import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
def read(p): return (ROOT / p).read_text()

def test_shared_assets_wired():
    for slug in ["silver-palace", "lol", "tft", "codes", "pokemon", "arc-raiders"]:
        s = read(f"site/extra/{slug}/index.html")
        assert "nexa-132b.css" in s and "nexa-132b.js" in s, slug
    s = read("site/templates/base.html")
    assert "nexa-132b.css" in s and "nexa-132b.js" in s

def test_132b_silver_top5_and_existing():
    js = read("site/static/js/nexa-132b.js")
    assert "MissionTop5Chips" in js and "titles.slice(0, 5)" in js
    s = read("site/extra/silver-palace/index.html")
    for marker in ["스포일러 가림", "3줄 답변 복사", 'role="progressbar"',
                   'aria-live="polite"', "mobileBackToList", "다음 행동"]:
        assert marker in s, marker

def test_132b_lol_balance_badges():
    css = read("site/static/css/nexa-132b.css")
    assert '.mod.pos::before{content:"상향 "}' in css
    assert '.mod.neg::before{content:"하향 "}' in css
    chrome = read("site/static/css/nexa-chrome.css")
    assert "--nx-up:" in chrome and "--nx-down:" in chrome

def test_132b_home_hierarchy_and_card():
    css = read("site/static/css/nexa-132b.css")
    assert '.nh-card[data-slug="tft"]{order:-3}' in css
    assert ".nh-chips .nh-chip:nth-child(n+4){display:none}" in css
    assert 'data-component="GameCard"' in read("scripts/build.py")
    assert "nexa:favs:v1" in read("site/static/js/hub.js")

def test_132b_codes_tools_tft():
    css = read("site/static/css/nexa-132b.css")
    assert 'data-nxs-game="codes"' in css and "min-height:44px" in css
    assert ".dc-table td.is-best" in css and ".plan li b" in css
    assert 'data-component="DeckCompare"' in read("site/extra/tft/index.html")
    assert "Escape" in read("site/static/js/nexa-132b.js")

def test_133b_pokemon_arc_ananta():
    css = read("site/static/css/nexa-132b.css")
    assert ".counts .x4" in css and ".wcard" in css
    assert 'body[data-game="ananta"]' in css
    assert 'data-component="PokemonGiftCountdown"' in read("site/extra/pokemon/index.html")

def test_134b_guide():
    js = read("site/static/js/nexa-132b.js")
    assert "GuideReadingProgress" in js and "progressbar" in js
    css = read("site/static/css/nexa-132b.css")
    assert ".guide-toc{position:sticky" in css and ".guide-summary" in css

def test_135b_doc():
    s = read("docs/135b-nextjs-ui-mapping.md")
    for marker in ["GameCard", "DeckCompare", "--nx-up", "--nx-touch", "nexa:favs:v1"]:
        assert marker in s, marker

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f()
    print(f"132_135b {len(fns)}/{len(fns)}")
