"""251-B: /lol/ 소환사 전적검색 입구 UI 계약 회귀."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
JS = (ROOT / "site/static/js/tierq-251b-lol-summoner.js").read_text(encoding="utf-8")
CSS = (ROOT / "site/static/css/tierq-251b-lol-summoner.css").read_text(encoding="utf-8")


def test_entry_markup_and_assets():
    assert 'id="tierq-251b-summoner"' in HTML
    assert "assets/css/tierq-251b-lol-summoner.css" in HTML
    assert "assets/js/tierq-251b-lol-summoner.js" in HTML
    # 최상단 컨트롤: 증바람 뷰보다 앞에 있어야 한다
    assert HTML.index('id="tierq-251b-summoner"') < HTML.index('id="view-mayhem"')
    assert 'aria-live="polite"' in HTML


def test_api_contract_and_honest_branches():
    assert "https://tierq-api.vercel.app/api/lol/summoner" in JS
    assert "encodeURIComponent(parsed.display)" in JS
    assert "Riot API 키 연결 준비 중" in JS
    assert "소환사를 찾을 수 없어요 (닉네임#태그 확인)" in JS
    assert "nexa:lol-summoner-recent:v1" in JS
    assert "MAX_RECENT = 3" in JS
    # 동결 파일·가짜 전적 금지
    assert "nexa-shared-data" not in JS


def test_cls_and_touch_targets():
    assert "min-height:148px" in CSS
    assert "min-height:44px" in CSS
    assert ".t251b-out{min-height:52px" in CSS


def test_pure_helpers_in_node():
    script = """
global.window = {};
require(process.argv[1]);
const h = window.__TIERQ250B__;
const out = {
  a: h.parseRiotId('Hide on bush#KR1'),
  b: h.parseRiotId('  페이커 '),
  bad: h.parseRiotId('이름#태그!'),
  empty: h.parseRiotId(''),
  wr: h.winRate(120, 98),
  wr0: h.winRate(0, 0),
  unconfigured: h.resultHtml({configured:false}),
  found: h.resultHtml({configured:true, riot_id:{display:'A#KR1'}, summoner:{level:512},
    leagues:[{queue_type:'RANKED_SOLO_5x5',tier:'DIAMOND',rank:'II',league_points:74,wins:120,losses:98}]}),
  notfound: h.errorHtml(404,'summoner_not_found'),
  xss: h.resultHtml({configured:true, riot_id:{display:'<b>x</b>#KR1'}, summoner:{level:1}, leagues:[]}),
};
console.log(JSON.stringify(out));
"""
    r = subprocess.run(
        ["node", "-e", script, str(ROOT / "site/static/js/tierq-251b-lol-summoner.js")],
        capture_output=True, text=True, timeout=30,
    )
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["a"] == {"gameName": "Hide on bush", "tagLine": "KR1", "display": "Hide on bush#KR1"}
    assert d["b"]["display"] == "페이커#KR1"
    assert d["bad"] is None and d["empty"] is None
    assert d["wr"] == 55.0 and d["wr0"] is None
    assert "준비 중" in d["unconfigured"]
    assert "DIAMOND II" in d["found"] and "74 LP" in d["found"] and "승률 55%" in d["found"]
    assert "자유 랭크" in d["found"] and "랭크 없음" in d["found"]
    assert "찾을 수 없어요" in d["notfound"]
    assert "<b>x</b>" not in d["xss"] and "&lt;b&gt;" in d["xss"]


def test_queue2_clean_ads_and_floor_jump_cls():
    # 256차 Queue 2: lol 파일 애드센스 제거(전역 제거는 피클 255-A, 이 파일만 뮤즈 몫)
    assert "adsbygoogle" not in HTML
    assert "google-adsense-account" not in HTML
    # 바닥 점프 CLS: chrome.css 320px 예약 오버라이드(252-A/253-A와 같은 방식)
    assert 'html[data-nxs-game="lol"] .prerender-summary { content-visibility: visible; contain-intrinsic-size: none; }' in HTML


def main():
    test_entry_markup_and_assets()
    test_api_contract_and_honest_branches()
    test_cls_and_touch_targets()
    test_pure_helpers_in_node()
    test_queue2_clean_ads_and_floor_jump_cls()
    print("251b OK")


if __name__ == "__main__":
    main()
