#!/usr/bin/env python3
"""069-C ARC/포켓몬 UI/UX 최적화 회귀 테스트.

arcraidershub 장점: 희귀도 필터(개수 병기)·보유(★) 추적·활성 필터 요약.
op.gg 장점: 랭킹 행 사용률 바·즐겨찾기(★)·초성 검색·스피드 순위·카운터 배율.
새 수치는 만들지 않는다 — 전부 기존 데이터(rar/사용률/종족값/상성표)에서 계산.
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

for token in ['id="f-rar"', 'id="f-active"', "setRar", "toggleOwned", "clearFilter",
              "nexa:arc:owned:v1", "★ 보유만", "classRank", "ownbtn", "<small>PvE</small>"]:
    check(f"arc has {token}", token in arc)
for token in ['id="pk-favonly"', "toggleFav", "setFavOnly", "nexa:pkm:favs:v1",
              "use-bar", "chosung", "nameMatch", "speedRank", "counterMul", "pk-fav"]:
    check(f"pkm has {token}", token in pkm)
for name, html in [("arc", arc), ("pkm", pkm)]:
    layer = html.split("069-C", 1)[1].split("</style>")[0]
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
    check(f"{name} 069-C font floor", bool(sizes) and all(s >= 11.5 for s in sizes))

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
rar = a.eval("document.getElementById('f-rar').innerHTML")
check("arc rarity chips with counts", "Legendary 4" in rar and "Common 6" in rar and "전체 26" in rar)
a.eval("setRar('Legendary')")
check("arc rarity filter 4", a.eval("document.getElementById('wcount').textContent").startswith("4 / 26"))
rows = a.eval("document.getElementById('wrows').innerHTML")
check("arc rarity rows only legendary", rows.count('class="wrow"') == 4 and "Legendary" in rows)
check("arc tier labels", "<small>PvE</small>" in rows and "<small>PvP</small>" in rows)
act = a.eval("document.getElementById('f-active').innerHTML")
check("arc active summary chip", "Legendary ×" in act and "전부 초기화" in act)
check("arc active visible", a.eval("document.getElementById('f-active').hidden") is False)
a.eval("clearFilter('rar')")
check("arc clear one filter", a.eval("document.getElementById('wcount').textContent").startswith("26 / 26")
      and a.eval("document.getElementById('f-active').hidden") is True)
# 보유 추적
a.eval("setPreset('owned')")
check("arc owned empty guide", "아직 ★ 보유 표시한 무기가 없습니다" in a.eval("document.getElementById('wrows').innerHTML"))
a.eval("resetFilters(); toggleOwned('Anvil'); toggleOwned('Ferro')")
check("arc owned persisted", a.eval("localStorage.getItem('nexa:arc:owned:v1')") == '["Anvil","Ferro"]')
check("arc owned count in header", "★ 보유 2종" in a.eval("document.getElementById('wcount').textContent"))
check("arc owned star filled", 'aria-label="Anvil 보유 해제"' in a.eval("document.getElementById('wrows').innerHTML"))
a.eval("setPreset('owned')")
rows = a.eval("document.getElementById('wrows').innerHTML")
check("arc owned-only list", rows.count('class="wrow"') == 2 and "Anvil" in rows and "Ferro" in rows)
check("arc planner star option", "★ Anvil" in a.eval("document.getElementById('pl-w1').innerHTML"))
a.eval("resetFilters(); toggleOwned('Anvil')")
check("arc owned toggle off", a.eval("localStorage.getItem('nexa:arc:owned:v1')") == '["Ferro"]')
# 상세: 클래스 순위 + 보유 토글
a.eval("openDetail('Anvil')")
modal = a.eval("document.getElementById('modal-box').innerHTML")
check("arc detail class rank", "내 순위" in modal and "편집 기준" in modal and "☆ 보유 표시" in modal)
a.eval("toggleOwned('Anvil')")
check("arc detail owned state", "★ 보유 중" in a.eval("document.getElementById('modal-box').innerHTML"))
a.eval("closeModal(); resetFilters()")
check("arc reset clears rarity+preset", a.eval("document.getElementById('wcount').textContent").startswith("26 / 26"))

# --- 포켓몬 동작 ---
p = ctx_for(pkm, "pkm-data", "function renderArena")
rows = p.eval("document.getElementById('rank-rows').innerHTML")
check("pkm usage bar in row", 'class="use-bar"' in rows and "width:100%" in rows)  # 1위 = 기준 100%
check("pkm fav star in row", 'class="pk-fav"' in rows and "즐겨찾기" in rows)
# 초성 검색: ㄴㄹㄹㄴ = 누리레느
p.eval("document.getElementById('pk-q').value='ㄴㄹㄹㄴ'; renderRank()")
rows = p.eval("document.getElementById('rank-rows').innerHTML")
check("pkm chosung search", "누리레느" in rows and rows.count('class="rrow-wrap"') == 1)
p.eval("document.getElementById('pk-q').value='ㅎㅋㄹㅇㅅ'; renderRank()")
check("pkm chosung garchomp", "한카리아스" in p.eval("document.getElementById('rank-rows').innerHTML"))
p.eval("resetRank()")
# 즐겨찾기
p.eval("setFavOnly()")
check("pkm fav empty guide", "아직 ★ 즐겨찾기한 포켓몬이 없습니다" in p.eval("document.getElementById('rank-rows').innerHTML"))
p.eval("toggleFav('garchomp'); toggleFav('primarina')")
check("pkm fav persisted", p.eval("localStorage.getItem('nexa:pkm:favs:v1')") == '["garchomp","primarina"]')
rows = p.eval("document.getElementById('rank-rows').innerHTML")
check("pkm fav-only list", rows.count('class="rrow-wrap"') == 2 and "한카리아스" in rows)
p.eval("resetRank()")
check("pkm reset clears favOnly", p.eval("document.getElementById('rank-rows').innerHTML").count('class="rrow-wrap"') == 10)
# 상세: 스피드 순위 + 카운터 배율 + 즐겨찾기 액션
p.eval("selectMon('garchomp')")  # 스피드 102, 드래곤·땅
detail = p.eval("document.getElementById('detail').innerHTML")
check("pkm detail speed rank", "42종 중" in detail and "위</span>" in detail)
check("pkm detail counter mul", "자속 ×" in detail and "커뮤니티" in detail)
check("pkm detail fav state", "★ 즐겨찾기 중" in detail)
# 카운터 배율 정확성: 한카리아스(드래곤·땅)에 얼음 자속 = ×4
check("pkm counterMul x4", p.eval("counterMul(MON['garchomp'], {t:['얼음']})") == 4)
check("pkm counterMul x2", p.eval("counterMul(MON['primarina'], {t:['전기']})") == 2)
check("pkm speedRank sane", 1 <= p.eval("speedRank(MON['garchomp'])") <= 42)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
