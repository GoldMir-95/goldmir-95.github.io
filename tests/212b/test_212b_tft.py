"""212-B Queue2: 피클 items.json 계약 직결·폴백·해시 공유 테스트.

- 계약 있음: 별칭/초성 검증 쿼리 11종 1순위, builds/decks 추천 보강
- 계약 없음(#370 미병합): 이름·계산 초성 폴백, 별칭은 안 됨을 정직하게
- 해시 공유 인코딩/디코딩, #tab-/#deck- 해시 비간섭
- provisional 가시 표기, 증강 19.1 기준 표기, 4x7 미니보드·코스트 테두리 유지
픽스처는 PR #370 스키마 샘플(/tmp/items.json) 복사본이다(운영 데이터 아님).
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
JS = (ROOT / "site/static/js/tierq-211b-tft.js").read_text(encoding="utf-8")
CSS = (ROOT / "site/static/css/tierq-211b-tft.css").read_text(encoding="utf-8")
FIXTURE = Path(__file__).parent / "items_fixture.json"


def _node(script):
    out = subprocess.run(
        ["node", "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _probe():
    return _node(
        f"""
const a = require('./site/static/js/tierq-211b-tft.js');
const c = require({json.dumps(str(FIXTURE))});
const page = JSON.parse(require('fs').readFileSync('site/extra/tft/index.html','utf8')
  .split('id="tft-data" type="application/json">')[1].split('</' + 'script>')[0]);
const queries = ['죽검','ㅈㅇㅇㄱ','무대','ㅁㅎㅇㄷㄱ','여눈','ㅇㄴ','ㄷㄱ','bf','태불망','보건','도장'];
const top = {{}};
for (const q of queries) {{ const r = a.searchContract(c, q); top[q] = r.length ? r[0].name : null; }}
const comps = page.components;
console.log(JSON.stringify({{
  valid: a.validItemsContract(c),
  validBad: [a.validItemsContract(null), a.validItemsContract({{}}),
             a.validItemsContract({{components:[{{key:'bf'}}],items:[]}})],
  top,
  boost: a.contractDeckBoost(c, {{bf:1, bow:1}}),
  boostNone: a.contractDeckBoost(null, {{bf:1}}),
  fallbackChoseong: (a.searchPageData(page, 'ㅈㅇㅇㄱ')[0] || {{}}).name || null,
  fallbackAlias: a.searchPageData(page, '죽검').length,
  fallbackName: (a.searchPageData(page, '여신의')[0] || {{}}).name || null,
  hash: a.encodeOwnedHash({{bf:2, bow:1}}, comps),
  hashRound: a.decodeOwnedHash('#tft-mat=bf2.bow', comps),
  hashForeign: a.decodeOwnedHash('#tab-decks', comps),
  hashUnknown: a.decodeOwnedHash('#tft-mat=zz9.bf', comps),
  rankNoContract: a.rank(page, {{bf:1, bow:1}}).length,
  rankContractTop: (a.rank(page, {{bf:1, bow:1}}, c)[0] || {{}}).contractHits,
  candidates: a.ITEMS_URL_CANDIDATES,
}}));
"""
    )


P = _probe()


def test_contract_schema_validation():
    assert P["valid"] is True
    assert P["validBad"] == [False, False, False]


def test_verification_queries_top_hit():
    assert P["top"] == {
        "죽검": "죽음의 검", "ㅈㅇㅇㄱ": "죽음의 검",
        "무대": "무한의 대검", "ㅁㅎㅇㄷㄱ": "무한의 대검",
        "여눈": "여신의 눈물", "ㅇㄴ": "여신의 눈물",
        "ㄷㄱ": "B.F. 대검", "bf": "B.F. 대검",
        "태불망": "태양불꽃 망토", "보건": "보석 건틀릿", "도장": "도적의 장갑",
    }


def test_builds_decks_boost():
    assert P["boost"]["craftableBuilds"][0]["name"] == "거인 학살자"  # bf+bow
    assert len(P["boost"]["hits"]) >= 10  # bf/bow decks 합집합
    assert P["boostNone"] == {"hits": {}, "craftableBuilds": []}
    assert P["rankContractTop"] >= 1


def test_fallback_without_contract():
    assert P["fallbackChoseong"] == "죽음의 검"  # 계산 초성은 폴백에서도
    assert P["fallbackAlias"] == 0  # 별칭은 계약 없으면 안 됨(하드코딩 금지)
    assert P["fallbackName"] == "여신의 눈물"
    assert P["rankNoContract"] > 0  # 211-B 추천 그대로
    assert "미연결" in JS and "이름·초성만" in JS  # 정직 표기(258-A 현행화: JS 문구 "별칭 미연결 · 이름·초성만")


def test_no_hardcoded_alias_data():
    for alias in ["태불망", "보건", "도장", "무대", "ㅈㅇㅇㄱ"]:
        assert alias not in JS, alias


def test_hash_share():
    assert P["hash"] == "#tft-mat=bf2.bow"
    assert P["hashRound"]["bf"] == 2 and P["hashRound"]["bow"] == 1
    assert P["hashForeign"] is None
    assert P["hashUnknown"]["bf"] == 1  # 모르는 키는 무시
    assert "data-tq211-share" in JS and "선택 공유" in JS
    assert 'cur.indexOf(HASH_PREFIX) !== 0' in JS  # #tab-/#deck- 비간섭


def test_runtime_fetch_candidates():
    assert P["candidates"][0] == "items.json"
    assert "TIERQ_TFT_ITEMS_URL" in JS and "opts.itemsUrl" in JS
    assert "credentials: \"same-origin\"" in JS


def test_provisional_and_augment_patch_labels():
    assert 'class="syn-prov">잠정</small>' in PAGE  # hover 아닌 가시 표기
    assert "증강 티어는 19.1 기준" in PAGE
    assert "확정 집계 전" in PAGE


def test_board_and_cost_border_kept():
    assert "tq211-board" in JS and "tq211-brow" in JS
    for cost in (1, 2, 3, 4, 5, 7):
        assert f".tq211-cost-{cost}" in CSS
    assert re.search(r"\.tq212-hit\s*\{[^}]*min-height:\s*44px", CSS)


def main() -> None:
    passed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            passed += 1
            print(f"PASS {name}")
    print(f"212b: {passed} passed")


if __name__ == "__main__":
    main()
