"""167-B: 포켓몬 싱글 TOP10·ARC 무기 핵심 지표 카드 (167-A SSOT 추림 내장)."""
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = ROOT / "site/static/js/nexa-166-167b.js"


def render():
    code = (
        f"const m=require({json.dumps(str(JS))});"
        "console.log(JSON.stringify({data:m.DATA,poke:m.pokemonHtml(),arc:m.arcHtml()}))"
    )
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_pokemon_top10_core_only():
    r = render()
    top = r["data"]["pokemon"]
    assert [m["rank"] for m in top] == list(range(1, 11))
    assert top[0]["ko"] == "누리레느" and top[9]["ko"] == "하마돈"
    assert r["poke"].count('class="nx166-card"') == 10
    # 핵심만: 1위 기술·도구·특성 채용률, 더블/ev 등 투머치 없음
    for word in ("기술", "도구", "특성", "종족값", "스피드"):
        assert word in r["poke"]
    for word in ("더블", "노력치", "방어 상성"):
        assert word not in r["poke"]
    assert "시즌 M-9" in r["poke"] and "2026-12-15 20:09 KST" in r["poke"]


def test_arc_26_weapons_conflict_and_unverified_hidden():
    r = render()
    weapons = r["data"]["arc"]
    assert len(weapons) == 26
    assert r["arc"].count('class="nx166-card"') == 26
    by_name = {w["name"]: w for w in weapons}
    # 교차 확인 충돌(rpm 단위/수치) 8종은 RPM·DPS 숨김
    assert sum(1 for w in weapons if w["rpm"] is None) == 8
    assert all(w["dps"] is None for w in weapons if w["rpm"] is None)
    # 사거리: Bettina 충돌·Equalizer 미확인 숨김, Dolabra 이중 모드 표기
    assert by_name["Bettina"]["range"] is None
    assert by_name["Equalizer"]["range"] is None
    assert by_name["Dolabra"]["range"] == "20/100m"
    assert "미확인" not in r["arc"]
    assert "패치 2.11.0" in r["arc"] and "2026-12-27" in r["arc"]


def test_no_competitor_brand_front_and_hub_includes():
    r = render()
    visible = re.sub(r'href="[^"]*"', "", r["poke"] + r["arc"])
    for brand in ("OP.GG", "op.gg", "lol.ps", "arcraidershub"):
        assert brand not in visible, brand
    for slug in ("pokemon", "arc-raiders"):
        hub = (ROOT / f"site/extra/{slug}/index.html").read_text(encoding="utf-8")
        assert hub.count("nexa-166-167b.css") == 1, slug
        assert hub.count("nexa-166-167b.js") == 1, slug
