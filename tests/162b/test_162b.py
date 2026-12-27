"""162-B 듀오 시너지 탐색기: 구조·unverified 정직 표기·데이터 소비 정규화."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_duo_view_segment_and_tabs():
    page = _read("site/extra/lol/index.html")
    for marker in ('id="tab-duo"', 'id="view-duo"', 'id="lsx-duo-root"',
                   'data-lsx-mode="solo"', 'data-lsx-mode="duo"',
                   'data-lsx-mode="mayhem"', "듀오 시너지 탐색기",
                   "unverified · 확인 중"):
        assert marker in page, marker
    assert "'mayhem', 'solo', 'duo'" in page


def test_duo_js_features_and_no_fabrication():
    js = _read("site/static/js/lol-solo.js")
    for marker in ("DUO_LANES", "바텀", "정글+미드", "탑+정글",
                   "data-lsx-duo-lane", "파트너 TOP5", "찰떡 듀오 TOP3",
                   "data-lsx-duo-expand", "aria-expanded", "3줄 요약 복사",
                   "duo-synergy.json", "__NEXA_LOL_DUO__", "e.key !== '/'",
                   "확인 중 — "):
        assert marker in js, marker
    css = _read("site/static/css/lol-solo.css")
    assert ".lsx-duo-subtabs button{min-height:44px" in css
    assert ".lsx-modes button{min-height:44px" in css
    # 데이터 파일이 없으면 unverified 경로가 기본이어야 한다
    if not (ROOT / "data/lol/duo-synergy.json").exists():
        assert "status: 'idle'" in js and "normalizeDuo" in js


def test_normalize_duo_with_fixture():
    """데이터가 들어오면 소비하는 구조: 별칭 스키마·초성 검색·TOP 추출."""
    script = r"""
global.window = {}; global.document = { getElementById: () => null,
  querySelectorAll: () => [], addEventListener: () => {} };
global.localStorage = { getItem: () => null, setItem: () => {} };
const fs = require('fs');
let src = fs.readFileSync(process.argv[1], 'utf8');
// lol-data 임베드 파싱부는 fixture 없이도 통과하도록 최소 스텁
src = src.replace("document.getElementById('lol-data').textContent", "'{\"champs\":[],\"solo\":[]}'");
eval(src);
const champs = [
  {id:'Ashe',name:'애쉬',playRate:{BOTTOM:9}},
  {id:'Lulu',name:'룰루',playRate:{UTILITY:8}},
  {id:'Ahri',name:'아리',playRate:{MIDDLE:7}},
  {id:'LeeSin',name:'리 신',playRate:{JUNGLE:6}},
];
const n = window.NEXA162B.normalizeDuo({patch:'26.24',checked_at:'2026-12-27',
  pairs:[{lane:'바텀',a:'Ashe',b:'룰루',winRate:54.2,games:1200,synergy:3.1},
         {lane:'jungle-mid',champA:'LeeSin',champB:'Ahri',win_rate:52}]}, champs);
console.log(JSON.stringify({status:n.status,pairs:n.pairs.length,
  lane0:n.pairs[0].lane,win0:n.pairs[0].win,
  partners:window.NEXA162B.duoPartners(n.pairs,'bottom','Ashe',5).length,
  top:window.NEXA162B.duoTopFor(n.pairs,'Ahri',3).length,
  cho:window.NEXA162B.duoQueryHit(n.pairs[0],'ㅇㅅ ㄹㄹ'),
  combo:window.NEXA162B.duoQueryHit(n.pairs[0],'애쉬+룰루'),
  summary:window.NEXA162B.duoSummary3(n.pairs[0],{},'https://example.test/#tab-duo'),
  empty:window.NEXA162B.normalizeDuo(null,champs).status,
  unverified:window.NEXA162B.normalizeDuo({status:'unverified',pairs:[{a:'Ashe',b:'Lulu'}]},champs).status}));
"""
    out = subprocess.run(["node", "-e", script, str(ROOT / "site/static/js/lol-solo.js")],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r["status"] == "ready" and r["pairs"] == 2
    assert r["lane0"] == "bottom" and r["win0"] == 54.2
    assert r["partners"] == 1 and r["top"] == 1
    assert r["cho"] and r["combo"]
    assert len(r["summary"].split("\n")) == 3 and "54.2%" in r["summary"]
    assert r["empty"] == "unverified" and r["unverified"] == "unverified"
