#!/usr/bin/env python3
"""074-C LoL 하단 통합: 슬롯 보드(내 1·우리 5·상대 5)+검색+세그먼트.
챔피언 칩 24개 반복 나열 제거, 기존 편집 계산·표기 유지, 선픽 안전→역할 유연 전환."""
import json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
fails = []
def ck(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

# 구조: 통합 카드 1개 + 슬롯/검색/세그먼트, 칩 나열 제거
for needle in ('data-074c="team-lab"', 'id="b071-mine"', 'id="d068-team-champs"',
               'id="b070-enemies"', 'id="c074-q"', 'data-c074-seg="counter"',
               'data-c074-seg="ally"', 'data-c074-seg="flex"', "역할 유연",
               "담당 역할 축 수 ×3", "쉬운 상대 1명당 +2",
               "내 힘든 상대를 쉬운 상대로 둔 아군 1명당 +3",
               "편집 추천 · 실경기 표본 아님"):
    ck(f"마커 {needle}", needle in lol)
ck("상대 칩 나열 제거", "data-b070-enemy" not in lol)
ck("내 픽 칩 나열 제거", "data-b071-mine" not in lol)
ck("선픽 안전 표기 제거", "선픽 안전" not in lol)
ck("통합 카드 1회", lol.count('data-074c="team-lab"') == 1)
css = lol[lol.index("074-C:"):lol.index("</style>", lol.index("074-C:"))]
sizes = [float(x) for x in re.findall(r"font-size:([\d.]+)px", css)]
ck("신규 CSS 글자 하한 11.5px", sizes and min(sizes) >= 11.5)
ck("터치 타깃 44px", "min-height:44px" in css)
ck("390px 오버플로 방지", "minmax(min(" in css and "minmax(0,1fr)" in css)

# 슬롯 채우기/교체/검색 제외 로직 실제 실행 (DOM·렌더는 스텁)
data = json.loads(re.search(r'id="lol-data"[^>]*>(.*?)</script>', lol, re.S).group(1))
slim = [{k: c[k] for k in ("id", "name", "en", "role", "tier", "aliases") if k in c}
        for c in data["champs"]]
core = lol[lol.index("  var c074Seg"):lol.index("  /* 069-B: 도감 즐겨찾기")]
# 검색 정규화·초성·매칭은 기존 함수 그대로 추출
search = lol[lol.index("  function norm("):lol.index("  function byId(")]
match = lol[lol.index("  function champMatches("):lol.index("  function renderChampList(")]
cho = re.search(r"var CHO = \[[^\]]*\];", lol).group(0)
js = cho + search + match + """
var D = {champs: LOL};
var state = {pick: null};
var b067Team = [], b070Enemies = [], b071Mine = null;
function esc(x){ return String(x); }
function byId(id){ for (var i=0;i<D.champs.length;i++) if (D.champs[i].id===id) return D.champs[i]; return null; }
function champCandidates(c){ return [c.name, c.en, c.role, c.tier].concat(c.aliases||[]); }
function isComposingEvent(e){ return !!(e && (e.isComposing || e.keyCode===229)); }
function render(){} function renderChampGrid(){} function renderTiers(){}
function renderFilters(){} function renderAugments(){} function renderCombos(){}
function syncHash(){} function b067RenderTeam(){} function b070RenderCounter(){}
function b071RenderAlly(){} function pickChamp(id){ state.pick=id; }
var document = { getElementById: function(){ return null; },
                 querySelectorAll: function(){ return []; } };
var window = {};
""" + core + """
var out = {};
c074Target = {group:'team', index:0}; c074Pick('Ashe');
out.team1 = b067Team.slice(); out.next1 = c074Target;
c074Pick('Jinx'); out.team2 = b067Team.slice();
c074Target = {group:'team', index:0}; c074Pick('Brand');
out.replaced = b067Team.slice();
out.searchCho = c074SearchRows('ㅇㅅ').map(function(c){return c.id;});
c074Target = {group:'team', index:2};
out.searchExcl = c074SearchRows('징크스').length;
c074Target = {group:'enemy', index:0}; c074Pick('Malphite');
out.enemy = b070Enemies.slice();
c074Target = {group:'mine', index:0}; c074Pick('Ahri');
out.mine = state.pick; out.mineInTeam = b067Team.indexOf('Ahri') !== -1;
c074SlotClear('team', 0); out.afterClear = b067Team.slice();
console.log(JSON.stringify(out));
"""
js = js.replace("LOL", json.dumps(slim, ensure_ascii=False), 1)
r = subprocess.run(["node"], input=js, capture_output=True, text=True)
ck("node 실행", r.returncode == 0)
if r.returncode != 0:
    print(r.stderr[-2000:])
else:
    o = json.loads(r.stdout.strip().splitlines()[-1])
    ck("슬롯 채우기+다음 칸 자동 이동", o["team1"] == ["Ashe"] and o["next1"] == {"group": "team", "index": 1})
    ck("연속 채우기", o["team2"] == ["Ashe", "Jinx"])
    ck("채운 칸 교체", o["replaced"] == ["Brand", "Jinx"])
    ck("초성 검색(ㅇㅅ→애쉬)", "Ashe" in o["searchCho"])
    ck("이미 넣은 챔피언 검색 제외", o["searchExcl"] == 0)
    ck("상대 슬롯 채우기", o["enemy"] == ["Malphite"])
    ck("내 챔피언→우리 팀 자동 포함", o["mine"] == "Ahri" and o["mineInTeam"] is True)
    ck("슬롯 비우기", o["afterClear"] == ["Jinx", "Ahri"])

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
