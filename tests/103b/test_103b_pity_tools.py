import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import tool_content as tc

def test_published():
    d=json.loads((ROOT/"data/tool-pages.json").read_text())
    tools={t["id"]:t for t in d["tools"]}
    for tid in tc.PITY_RENDERERS:
        assert tools[tid]["status"]=="published"
        assert tools[tid]["content"]["renderer"]==tid

def test_calc_and_render():
    assert tc.pity_calc(62,False,4480,90)=={"pity":62,"remaining":28,"max_wishes":118,
        "max_currency":18880,"affordable":28,"shortfall_wishes":90,"shortfall_currency":14400}
    assert tc.pity_calc(999,True,-5,80)["pity"]==79
    md=(ROOT/"docs/101a-next-seo-data.md").read_text()
    for tid,render in (("genshin-pity-calculator",tc.render_genshin_pity),
                       ("starrail-warp-calculator",tc.render_starrail_warp)):
        data,faq=tc.extract_doc_blocks(md,tid,tid,prefix="101A")
        html=render(data,faq,hub_href="../",label=tid)
        assert f'data-tool-content="{tid}"' in html
        assert "data-tc-pity-result" in html and "자주 묻는 질문" in html
