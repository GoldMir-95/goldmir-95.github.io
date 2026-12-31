"""쿠폰 SSOT 단일화 회귀(252-B): 허브 3곳에 로컬 목록이 없고 공용 데이터를 직접 렌더하는지."""
import json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
def read(p): return (ROOT/p).read_text(encoding="utf-8")
HUBS = {"genshin": "site/extra/genshin/index.html", "starrail": "site/extra/starrail/index.html", "wuwa": "site/extra/wuwa/index.html"}
def test_hubs_render_ssot_directly():
    for game, path in HUBS.items():
        html = read(path)
        assert "splitCodes" in html and "classifyCodeStatus" in html, game
        assert not re.findall(r'\{ code: "[A-Z0-9]+"', html), game
        for var in ("CODES_OK", "CODES_ACTIVE", "CODES_SOFT", "CODES_DEAD", "CODES_EXPIRED"):
            assert f"var {var}" not in html, (game, var)
def test_static_code_counts_match_ssot():
    # 2027-01-01 기준 SSOT 활성(공식 확인+사용 성공 제보) 원신 9(261-A TSARITSA·HAPPYNEWYEAR 포함) · 스타레일 6 · 명조 1, 스타레일 만료 11
    gi = read(HUBS["genshin"]); sr = read(HUBS["starrail"]); wu = read(HUBS["wuwa"])
    assert '<small id="tabcount-codes">9</small>' in gi and 'id="rail-code-count">9개</span>' in gi
    assert '<small id="tabcount-codes">6</small>' in sr and 'id="code-dead-count">11개</span>' in sr
    assert '<small id="tabcount-codes">1</small>' in wu
def test_expired_pj2k_not_active_in_genshin_hub():
    # PJ2KEBRAYSRM 은 SSOT 만료 목록에만 있고 허브 로컬 활성 목록 자체가 없다.
    shared = read("site/static/js/nexa-shared-data.js")
    assert '"code": "PJ2KEBRAYSRM"' in shared.split("var EXPIRED")[1]
    assert "PJ2KEBRAYSRM" not in read(HUBS["genshin"]).split("function classifyCodes")[1].split("function codeBadge")[0]
def test_silver_guide_faq_questions_unique():
    qs = []
    for f in sorted((ROOT/"data/guides").glob("silver-*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        qs += [i["q"]["ko"] for i in d.get("faq", [])]
    assert len(qs) == len(set(qs)), [q for q in qs if qs.count(q) > 1]
def test_home_banner_stale_guard():
    assert "asOfDate" in read("site/static/js/nexa-132b.js")
