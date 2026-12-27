"""166-B: TFT 덱별 4~7레벨 빌드업·초밥 우선순위 (166-A SSOT 추림 내장)."""
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = ROOT / "site/static/js/nexa-166-167b.js"
CSS = ROOT / "site/static/css/nexa-166-167b.css"


def render():
    code = (
        f"const m=require({json.dumps(str(JS))});"
        "console.log(JSON.stringify({data:m.DATA,tft:m.tftHtml(),"
        "decks:m.DATA.tft.map(d=>m.tftDeckHtml(d))}))"
    )
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_tft_11_decks_levels_4_to_7():
    r = render()
    decks = r["data"]["tft"]
    assert len(decks) == 11
    for d in decks:
        for lv in "4567":
            # 레벨 수만큼 유닛 (관측 보드 그대로)
            assert len(d["levels"][lv]) == int(lv), (d["id"], lv)
        assert 1 <= len(d["carousel"]) <= 4
    assert 'data-166b="tft-buildup"' in r["tft"]
    assert r["tft"].count("<option") == 11
    for lv in "4567":
        assert f"{lv}레벨" in r["decks"][0]
    assert "초밥 우선" in r["decks"][0]


def test_unverified_marked_not_hidden_or_faked():
    r = render()
    decks = r["data"]["tft"]
    # 166-A counts: verified_levels 33 / unverified 11, carousel verified 2
    assert sum(d["ok"][lv] for d in decks for lv in "4567") == 33
    assert sum(d["carouselOk"] for d in decks) == 2
    joined = "".join(r["decks"])
    assert joined.count("표본 적음") == 11
    assert joined.count("편집 순서") == 9
    assert "미확인" not in joined


def test_source_date_and_no_competitor_brand_front():
    r = render()
    visible = re.sub(r'href="[^"]*"', "", r["tft"])
    for brand in ("OP.GG", "op.gg", "lol.ps", "lolchess"):
        assert brand not in visible, brand
    assert "19.2b" in r["tft"] and "2026-12-27" in r["tft"]
    assert "원본" in r["tft"]


def test_hub_include_two_lines_and_mobile_css():
    hub = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
    assert hub.count("nexa-166-167b.css") == 1
    assert hub.count("nexa-166-167b.js") == 1
    css = CSS.read_text(encoding="utf-8")
    assert "minmax(0,1fr)" in css and "@media (max-width:480px)" in css
    assert "min-height:44px" in css
