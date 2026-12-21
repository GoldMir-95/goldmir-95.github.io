#!/usr/bin/env python3
"""066-C ARC/포켓몬 UX 회귀 테스트.

065-C(무기표 프리셋·비교, 포켓몬 랭킹 비교·검색)와 겹치지 않는 나머지 탭:
ARC 플래너 진단·로드아웃 복사, 맵 해금 판수·플래너 연동, ARC 적 검색·정렬,
체크리스트 그룹 진행 / 포켓몬 공격 상성, 파티 저항·스피드·보완 후보·복사,
배틀팀→파티 체커, 세팅 복사, 이름 클릭 상세(메가·코어·도구·커뮤니티·상승픽·레이팅).
quickjs가 있으면 인라인 스크립트를 가짜 DOM에서 실제 실행해 검증한다.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


arc = (ROOT / "site/extra/arc-raiders/index.html").read_text(encoding="utf-8")
pkm = (ROOT / "site/extra/pokemon/index.html").read_text(encoding="utf-8")

for token in ['id="plan-diag"', 'id="my-rounds"', 'id="arc-q"', 'id="f-arcsort"',
              "renderPlanDiag", "copyPlan", "setMyRounds", "planMap",
              "setArcQ", "setArcSort", "resetArcFilter", "nexa:arc:rounds:v1",
              "chk-prog", "이 맵으로 플래너 짜기"]:
    check(f"arc has {token}", token in arc)
for token in ['id="offense-line"', "공격 상성 (자속)", "addToParty", "copyParty",
              "loadTeam", "copyBuild", "partyAddDetail", "nameBtn",
              "보완 후보", "스피드 순서", "파티 체커에 넣기", "detail-actions"]:
    check(f"pkm has {token}", token in pkm)
for name, html in [("arc", arc), ("pkm", pkm)]:
    layer = html.split("066-C", 1)[1].split("</style>")[0]
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
    check(f"{name} 066-C font floor", bool(sizes) and all(s >= 11.5 for s in sizes))

try:
    import quickjs
except ImportError:
    print("SKIP quickjs 없음 — 동작 검증 생략")
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)

MOCK = r"""
function __mkEl(id){return{id:id,textContent:"",innerHTML:"",value:"",hidden:false,options:{length:0},
 style:{},dataset:{},_attrs:{},_listeners:{},classList:{_c:{},
  add:function(c){this._c[c]=true;},remove:function(c){delete this._c[c];},
  toggle:function(c,on){if(on===undefined)on=!this._c[c];if(on)this._c[c]=true;else delete this._c[c];return !!this._c[c];},
  contains:function(c){return !!this._c[c];}},
 setAttribute:function(k,v){this._attrs[k]=String(v);if(k==="hidden")this.hidden=true;},
 getAttribute:function(k){return this._attrs[k]===undefined?null:this._attrs[k];},
 removeAttribute:function(k){delete this._attrs[k];},
 addEventListener:function(t,fn){(this._listeners[t]=this._listeners[t]||[]).push(fn);},
 focus:function(){},blur:function(){},querySelector:function(){return null;},
 closest:function(){return null;},scrollIntoView:function(){}};}
var __els={};
function __getEl(id){if(!__els[id])__els[id]=__mkEl(id);return __els[id];}
var location={hash:"",href:"http://127.0.0.1/"};
var history={replaceState:function(_s,_t,url){location.hash=url;},pushState:function(){},back:function(){}};
var document={documentElement:{dataset:{theme:"light"},getAttribute:function(){return "ko";}},
 body:{style:{}},getElementById:function(id){return __getEl(id);},
 querySelector:function(){return null;},querySelectorAll:function(){return [];},
 addEventListener:function(){},createElement:function(){return __mkEl("_"+Math.random());},head:{appendChild:function(){}}};
var window=globalThis;
window.addEventListener=function(){};
window.localStorage={_d:{},getItem:function(k){return this._d[k]===undefined?null:this._d[k];},
 setItem:function(k,v){this._d[k]=String(v);},removeItem:function(k){delete this._d[k];}};
var setTimeout=function(fn,ms){return 1;};var clearTimeout=function(){};
var NXS={portrait:function(o){return '<span class="nxs">'+o.name+'</span>';}};
"""


def ctx_for(html, data_id, marker):
    data = re.search(rf'<script id="{data_id}" type="application/json">(.*?)</script>', html, re.S)
    script = next(s for s in re.findall(r"<script>(.*?)</script>", html, re.S) if marker in s)
    ctx = quickjs.Context()
    ctx.eval(MOCK)
    ctx.eval(f"document.getElementById('{data_id}').textContent = {json.dumps(data.group(1))};")
    ctx.eval(script)
    return ctx


# --- ARC 동작 ---
a = ctx_for(arc, "arc-data", "function toggleCmp")
diag = a.eval("document.getElementById('plan-diag').innerHTML")
check("arc diag default ok+stacks", "점검 통과" in diag and "2스택" in diag and "따로 챙겨야" in diag)
a.eval("document.getElementById('pl-w2').value='Ferro'; onPlan()")
check("arc diag same weapon", "같은 Ferro" in a.eval("document.getElementById('plan-diag').innerHTML"))
a.eval("document.getElementById('pl-w2').value='Stitcher'; document.getElementById('pl-q2').value='밴디지'; document.getElementById('pl-q3').value=''; onPlan()")
diag = a.eval("document.getElementById('plan-diag').innerHTML")
check("arc diag dup+empty quick", "퀵유즈 중복" in diag and "빈 슬롯 1개" in diag)
a.eval("document.getElementById('pl-ammo').value='0'; onPlan()")
check("arc diag ammo zero", "탄약이 0발" in a.eval("document.getElementById('plan-diag').innerHTML"))
text = a.eval("copyPlan()")
check("arc copyPlan text", "ARC 로드아웃" in text and "Ferro" in text and "퀵유즈" in text)
# 맵 해금 판수
a.eval("setMyRounds(10)")
maps = a.eval("document.getElementById('map-grid').innerHTML")
check("arc map lock remaining", "해금까지 2판 남음" in maps and "해금됨" in maps)  # Spaceport 12판
check("arc rounds persisted", a.eval("localStorage.getItem('nexa:arc:rounds:v1')") == "10")
check("arc map plan button", "planMap('Dam Battlegrounds')" in maps)
a.eval("planMap('Buried City')")
check("arc planMap sets planner", a.eval("document.getElementById('pl-map').value") == "Buried City")
a.eval("setMyRounds('')")
check("arc rounds cleared", a.eval("localStorage.getItem('nexa:arc:rounds:v1')") is None
      and "해금까지" not in a.eval("document.getElementById('map-grid').innerHTML"))
# ARC 적 검색·정렬
a.eval("setArcQ('스러스터')")
n = a.eval("document.getElementById('acount').textContent")
check("arc enemy search weak", not n.startswith("26") and not n.startswith("0"))
check("arc enemy search hits", "Wasp" in a.eval("document.getElementById('arc-grid').innerHTML"))
a.eval("setArcQ('없는적xyz')")
check("arc enemy empty+reset", "resetArcFilter" in a.eval("document.getElementById('arc-grid').innerHTML"))
a.eval("resetArcFilter(); setArcSort('경험치순')")
grid = a.eval("document.getElementById('arc-grid').innerHTML")
check("arc enemy xp sort top", grid.index("Queen") < grid.index("Wasp"))
a.eval("setArcSort('이름순')")
grid = a.eval("document.getElementById('arc-grid').innerHTML")
check("arc enemy name sort", grid.index("ARC Frigate") < grid.index("Wasp"))
a.eval("resetArcFilter()")
check("arc enemy reset 26", a.eval("document.getElementById('acount').textContent").startswith("26"))
# 체크리스트 그룹 진행
chk = a.eval("document.getElementById('chk-groups').innerHTML")
check("arc checklist group progress", chk.count("chk-prog") == 3 and "0 / 9" in chk)

# --- 포켓몬 동작 ---
p = ctx_for(pkm, "pkm-data", "function renderArena")
off = p.eval("document.getElementById('offense-line').innerHTML")
# 누리레느 물·페어리 자속: 불꽃·땅·바위·격투·드래곤·악 잘 박힘
check("pkm offense strong", "공격 상성" in off and "드래곤 ×2" in off and "불꽃 ×2" in off)
p.eval("selectMon('garchomp')")  # 드래곤·땅
off = p.eval("document.getElementById('offense-line').innerHTML")
check("pkm offense follows mon", "강철 ×2" in off and "전기 ×2" in off and "없음" in off.split("막힘")[1])
# 파티: 공통 약점 + 보완 후보 + 스피드
p.eval("addToParty('garchomp'); addToParty('dragonite')")  # 둘 다 얼음 약점
party = p.eval("document.getElementById('party-result').innerHTML")
check("pkm party danger", "공통 약점" in party and "얼음" in party)
check("pkm party speed+resist", "스피드 순서" in party and "받아낼 수 있는 타입" in party)
check("pkm party suggest", "보완 후보" in party and "addToParty(" in party)
check("pkm party dup rejected", p.eval("addToParty('garchomp')") is False)
check("pkm party copy text", "한카리아스" in p.eval("copyParty()"))
# 팀 불러오기
p.eval("loadTeam(0)")
party = p.eval("document.getElementById('party-result').innerHTML")
check("pkm loadTeam fills party", "갑주무사" in party and "망나뇽" in party)
check("pkm team members clickable", "mem-btn" in p.eval("document.getElementById('teams').innerHTML"))
check("pkm build copy text", "돌격조끼" in p.eval("copyBuild(0)"))
# 이름 클릭: 메가·코어·도구·커뮤니티·상승픽·레이팅
check("pkm mega clickable", "selectMon('golisopod'" in p.eval("document.getElementById('tbl-mega').innerHTML"))
check("pkm core clickable", "selectMon('rillaboom'" in p.eval("document.getElementById('tbl-core').innerHTML"))
check("pkm items clickable", "selectMon('primarina'" in p.eval("document.getElementById('items').innerHTML"))
check("pkm comm clickable", "name-btn" in p.eval("document.getElementById('comm-bars').innerHTML"))
check("pkm risers clickable", "name-btn" in p.eval("document.getElementById('risers').innerHTML"))
check("pkm rating clickable", "name-btn" in p.eval("document.getElementById('rating-split').innerHTML"))
# 상세 액션
p.eval("selectMon('heatran')")
detail = p.eval("document.getElementById('detail').innerHTML")
check("pkm detail actions", "detail-actions" in detail and "비교에 담기" in detail and "파티에 추가" in detail)
p.eval("togglePkCmp('heatran'); renderDetail()")
check("pkm detail cmp state", "비교 담김" in p.eval("document.getElementById('detail').innerHTML"))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
