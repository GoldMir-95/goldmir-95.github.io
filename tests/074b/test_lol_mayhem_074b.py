#!/usr/bin/env python3
"""074-B LoL 증바람: 포지션 표/필터/표기 제거, 전 챔피언 목록(상세 24 + 도감 연결),
보정 데이터 없는 챔피언의 보정 칸 숨김. 없는 티어·점수는 만들지 않는다."""
import json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
fails = []
def ck(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

# 1) 증바람 포지션 제거 (솔로 섹션 포지션은 유지)
for gone in ('id="pos-filters"', 'id="b070-matrix"', "포지션 × 티어", "선픽 안전",
             "챔피언 · 포지션", "function setPos", "posLabel"):
    ck(f"증바람 잔존 없음: {gone}", gone not in lol)
ck("솔로 포지션 필터 유지", 'data-solo-pos="top"' in lol and "솔로 랭크 포지션 필터" in lol)
ck("역할군 필터 유지", 'id="role-filters"' in lol and "역할군·티어 필터" in lol)

# 2) 전체 챔피언 목록 마커·배지·NEXA 표기
for mark in ('data-074b="all-champs"', 'id="b074-all-grid"', 'id="kpi-all"',
             "전체 챔피언", "도감 상세로 연결", "상세 추천 24명",
             "loadRoster(); /* 074-B", "추천"):
    ck(f"전체 목록 마커: {mark}", mark in lol)
css = lol[lol.index("074-B: 증바람 전체 챔피언"):lol.index("</style>", lol.index("074-B: 증바람 전체 챔피언"))]
sizes = [float(x) for x in re.findall(r"font-size:([\d.]+)px", css)]
ck("신규 CSS 글자 하한 11.5px", sizes and min(sizes) >= 11.5)
ck("터치 타깃 44px", "min-height:44px" in css)
ck("390px 오버플로 방지 minmax(0,1fr)", "minmax(0,1fr)" in css)

# 3) 보정 미확인 화면 표기 없음 (데이터의 null/문자열 자체는 날조 방지용으로 유지)
ck("'보정 미확인' 화면 표기 없음", ">보정 미확인<" not in lol and "'보정 미확인'" not in lol)
data = json.loads(re.search(r'id="lol-data"[^>]*>(.*?)</script>', lol, re.S).group(1))
ck("상세 추천 24명 유지", len(data["champs"]) == 24)
ck("보정 없는 챔피언 데이터는 null 유지(날조 없음)", any(
    c["mod"] == {"dealt": None, "taken": None, "haste": None, "heal": None}
    for c in data["champs"]))

def extract(start, end):
    return lol[lol.index(start):lol.index(end, lol.index(start))]

# 4) 순수 로직 실제 실행 (node)
detail = {c["id"]: {"id": c["id"], "tier": c["tier"]} for c in data["champs"]}
js = (
    "var state = { role: '전체', tierF: '전체', q: '' };\n"
    "var DETAIL = " + json.dumps(detail) + ";\n"
    "function byId(id) { return DETAIL[id] || null; }\n"
    "var ROSTER_TAGS = [['전체',''],['전사','Fighter'],['탱커','Tank'],['메이지','Mage'],['암살자','Assassin'],['원딜','Marksman'],['서폿','Support']];\n"
    "function rosterTagKo(t){ for(var i=0;i<ROSTER_TAGS.length;i++) if(ROSTER_TAGS[i][1]===t) return ROSTER_TAGS[i][0]; return t; }\n"
    "var roster = { all: [\n"
    "  {id:'Aatrox',name:'아트록스',title:'다르킨의 검',tags:['Fighter','Tank'],image:{full:'Aatrox.png'}},\n"
    "  {id:'Ahri',name:'아리',title:'구미호',tags:['Mage','Assassin'],image:{full:'Ahri.png'}},\n"
    "  {id:'Ashe',name:'애쉬',title:'서리 궁수',tags:['Marksman'],image:{full:'Ashe.png'}},\n"
    "  {id:'Lulu',name:'룰루',title:'요정 마법사',tags:['Support','Mage'],image:{full:'Lulu.png'}},\n"
    "  {id:'Zed',name:'제드',title:'그림자의 주인',tags:['Assassin'],image:{full:'Zed.png'}} ] };\n"
    + extract("  var CHO = ", "  var TABS = ")
    + extract("  function norm(", "  function byId(")
    + extract("  function esc(", "  /* ---------------- 공유 URL")
    + extract("  function d68ModRow(", "  /* 스킬 표:")
    + extract("  var ROLE_TAG = ", "  function renderMayhemAll()")
    + """
function ids() { return mayhemAllList().map(function (c) { return c.id; }); }
var out = {};
out.all = ids();
state.role = '메이지'; out.mage = ids();
state.role = '서포터'; out.support = ids();
state.role = '전체'; state.tierF = 'S'; out.tierS = ids();
state.tierF = '전체'; state.q = 'ㅇㅌㄹㅅ'; out.choseong = ids();
state.q = 'zed'; out.english = ids();
state.q = ''; out.luluRoles = mayhemAllRoles(roster.all[3]);
out.modUnknown = modChips({dealt:null,taken:null,haste:null,heal:null});
out.modNone = modChips({dealt:'0%',taken:'0%',haste:'0',heal:'0%'});
out.modKnown = modChips({dealt:'-10%',taken:'+5%',haste:'0',heal:'0%'});
out.rowUnknown = d68ModRow('가하는 피해', null, false);
out.rowKnown = d68ModRow('가하는 피해', '-10%', false);
console.log(JSON.stringify(out));
"""
)
out = subprocess.run(["node"], input=js, capture_output=True, text=True)
ck("node 실행", out.returncode == 0)
if out.returncode != 0:
    print(out.stderr[-500:])
else:
    r = json.loads(out.stdout.strip().splitlines()[-1])
    ck("전체 목록 전원 표시", r["all"] == ["Aatrox", "Ahri", "Ashe", "Lulu", "Zed"])
    ck("역할 필터(메이지 태그)", r["mage"] == ["Ahri", "Lulu"])
    ck("역할 필터(서포터=Support 태그)", r["support"] == ["Lulu"])
    ck("티어 필터는 상세 추천만(없는 티어 안 만듦)", r["tierS"] == ["Ahri"])
    ck("초성 검색으로 상세 없는 챔피언 찾기", r["choseong"] == ["Aatrox"])
    ck("영문 검색으로 상세 없는 챔피언 찾기", r["english"] == ["Zed"])
    ck("역할 표기 서포터로 통일", r["luluRoles"] == "서포터 · 메이지")
    ck("보정 데이터 없으면 정보 없음 칩(214-B)", "보정 정보 없음" in r["modUnknown"])
    ck("확인된 보정 없음은 표기", "보정 없음" in r["modNone"])
    ck("보정 값 칩 유지", "딜 -10%" in r["modKnown"] and "받피 +5%" in r["modKnown"])
    ck("보정 데이터 없으면 상세 행 숨김", r["rowUnknown"] == "")
    ck("보정 상세 행 유지", "-10%" in r["rowKnown"])

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
