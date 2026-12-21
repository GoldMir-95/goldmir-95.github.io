#!/usr/bin/env python3
"""070-C ARC/포켓몬 UI/UX 보완 회귀 테스트.

065-C(비교·프리셋)·066-C(플래너 진단·파티)·069-C(희귀도·보유/즐겨찾기·사용률 바)와
겹치지 않는 부족점: ARC 이론 DPS(피해×연사/60 계산)·최근 본 무기,
포켓몬 랭킹 TOP 펼치기(11위 이하 접근)·최근 본 포켓몬·타입 필터 개수.
새 수치는 만들지 않는다 — 전부 기존 데이터에서 계산한다.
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

for token in ['id="w-recent"', "dpsOf", "DPS순", "이론 DPS", "pushRecent",
              "clearRecent", "nexa:arc:recent:v1", "최근 본 무기"]:
    check(f"arc has {token}", token in arc)
for token in ['id="pk-recent"', 'id="rank-expand"', "toggleRankExpand",
              "nexa:pkm:recent:v1", "최근 본 포켓몬", "모든 타입 ("]:
    check(f"pkm has {token}", token in pkm)
for name, html in [("arc", arc), ("pkm", pkm)]:
    layer = html.split("070-C", 1)[1].split("</style>")[0]
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
    check(f"{name} 070-C font floor", bool(sizes) and all(s >= 11.5 for s in sizes))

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
# 이론 DPS: Torrente 8×800/60=106.7(최고), Bobcat 6×1000/60=100, Anvil 40×40/60=26.7
check("arc dps torrente", a.eval("dpsOf({dmg:'8',rpm:'800'})") == 106.7)
check("arc dps bobcat", a.eval("dpsOf({dmg:'6',rpm:'1000'})") == 100)
check("arc dps anvil", a.eval("dpsOf({dmg:'40',rpm:'40'})") == 26.7)
a.eval("setSort('DPS순')")
rows = a.eval("document.getElementById('wrows').innerHTML")
check("arc dps sort top", rows.index("Torrente") < rows.index("Bobcat") < rows.index("Anvil"))
a.eval("resetFilters(); toggleCmp('Bobcat'); toggleCmp('Anvil')")
cmp_html = a.eval("document.getElementById('cmp-body').innerHTML")
check("arc cmp dps row+winner", "이론 DPS" in cmp_html and cmp_html.count('class="cmp-win"') >= 1)
# 최근 본 무기: 상세 연 순서, 중복은 앞으로, 최대 6
check("arc recent hidden initially", a.eval("document.getElementById('w-recent').hidden") is True)
a.eval("openDetail('Anvil'); closeModal(); openDetail('Ferro'); closeModal(); openDetail('Anvil'); closeModal()")
check("arc recent persisted dedup", a.eval("localStorage.getItem('nexa:arc:recent:v1')") == '["Anvil","Ferro"]')
recent = a.eval("document.getElementById('w-recent').innerHTML")
check("arc recent strip order", "최근 본 무기" in recent and recent.index("Anvil") < recent.index("Ferro")
      and a.eval("document.getElementById('w-recent').hidden") is False)
check("arc detail dps shown", "이론 DPS" in a.eval("document.getElementById('modal-box').innerHTML")
      and "전탄 명중 가정" in a.eval("document.getElementById('modal-box').innerHTML"))
a.eval("clearRecent()")
check("arc recent cleared", a.eval("localStorage.getItem('nexa:arc:recent:v1')") == "[]"
      and a.eval("document.getElementById('w-recent').hidden") is True)

# --- 포켓몬 동작 ---
p = ctx_for(pkm, "pkm-data", "function renderArena")
rows = p.eval("document.getElementById('rank-rows').innerHTML")
check("pkm top10 default", rows.count('class="rrow-wrap"') == 10 and "브리두라스" not in rows)
exp = p.eval("document.getElementById('rank-expand').textContent")
check("pkm expand label", "TOP 25까지 보기" in exp)
p.eval("toggleRankExpand()")
rows = p.eval("document.getElementById('rank-rows').innerHTML")
check("pkm expanded 25", rows.count('class="rrow-wrap"') == 25 and "브리두라스" in rows and "개굴닌자" in rows)
check("pkm expanded title", "TOP 25" in p.eval("document.getElementById('rank-title').textContent"))
check("pkm collapse label", "TOP 10으로 접기" in p.eval("document.getElementById('rank-expand').textContent"))
p.eval("toggleRankExpand()")
check("pkm collapsed back", p.eval("document.getElementById('rank-rows').innerHTML").count('class="rrow-wrap"') == 10)
# 더블은 12종까지, 형식 전환 시 접힘
p.eval("toggleRankExpand(); setMode('double')")
rows = p.eval("document.getElementById('rank-rows').innerHTML")
check("pkm double resets expand", rows.count('class="rrow-wrap"') == 10
      and "TOP 12까지 보기" in p.eval("document.getElementById('rank-expand').textContent"))
p.eval("toggleRankExpand()")
check("pkm double expanded 12", p.eval("document.getElementById('rank-rows').innerHTML").count('class="rrow-wrap"') == 12)
p.eval("setMode('single'); resetRank()")
# 타입 필터 개수: 전체 42종 중 드래곤 8종, value는 타입명 그대로
opts = p.eval("document.getElementById('pk-type').innerHTML")
check("pkm type counts", "모든 타입 (42종)" in opts and 'value="드래곤">드래곤 · 8종' in opts)
p.eval("document.getElementById('pk-type').value='드래곤'; renderRank()")
check("pkm type filter still works", "한카리아스" in p.eval("document.getElementById('rank-rows').innerHTML"))
check("pkm expand hidden while filtering", p.eval("document.getElementById('rank-expand').hidden") is True)
p.eval("resetRank()")
# 최근 본 포켓몬
check("pkm recent hidden initially", p.eval("document.getElementById('pk-recent').hidden") is True)
p.eval("selectMon('garchomp'); selectMon('heatran'); selectMon('garchomp')")
check("pkm recent persisted dedup", p.eval("localStorage.getItem('nexa:pkm:recent:v1')") == '["garchomp","heatran"]')
recent = p.eval("document.getElementById('pk-recent').innerHTML")
check("pkm recent strip order", "최근 본 포켓몬" in recent and recent.index("한카리아스") < recent.index("히드런"))
p.eval("clearRecent()")
check("pkm recent cleared", p.eval("localStorage.getItem('nexa:pkm:recent:v1')") == "[]"
      and p.eval("document.getElementById('pk-recent').hidden") is True)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
