"""쿠폰 이중 관리 드리프트 회귀: 허브 하드코딩 목록이 SSOT와 같은 집합인지."""
import json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
def read(p): return (ROOT/p).read_text(encoding="utf-8")
def ssot(game):
    s = read("site/static/js/nexa-shared-data.js")
    return {m.group(2) for m in re.finditer(r'\{"g": "(\w+)",[^}]*?"code": "([^"]+)"', s) if m.group(1)==game}
def hub(path):
    return set(re.findall(r'\{ code: "([^"]+)"', read(path)))
def test_hub_coupon_sets_match_ssot():
    assert hub("site/extra/genshin/index.html") == ssot("genshin")
    assert hub("site/extra/starrail/index.html") == ssot("starrail")
    assert hub("site/extra/wuwa/index.html") == ssot("wuwa")
def test_static_code_counts_match_hub_lists():
    gi = read("site/extra/genshin/index.html")
    ok = gi.split("var CODES_OK")[1].split("];")[0]
    n = len(re.findall(r'\{ code: "', ok))
    assert f'<small id="tabcount-codes">{n}</small>' in gi
    assert f'id="rail-code-count">{n}개</span>' in gi
    sr = read("site/extra/starrail/index.html")
    dead = sr.split("var CODES_EXPIRED")[1].split("];")[0]
    dn = len(re.findall(r'\{ code: "', dead))
    assert f'id="code-dead-count">{dn}개</span>' in sr
def test_expired_pj2k_not_active_in_genshin_hub():
    h = read("site/extra/genshin/index.html")
    ok = h.split("var CODES_OK")[1].split("var CODES_SOFT")[0]
    assert "PJ2KEBRAYSRM" not in ok
    assert "PJ2KEBRAYSRM" in h.split("var CODES_DEAD")[1].split("];")[0]
def test_silver_guide_faq_questions_unique():
    qs = []
    for f in sorted((ROOT/"data/guides").glob("silver-*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        qs += [i["q"]["ko"] for i in d.get("faq", [])]
    assert len(qs) == len(set(qs)), [q for q in qs if qs.count(q) > 1]
def test_home_banner_stale_guard():
    assert "asOfDate" in read("site/static/js/nexa-132b.js")
