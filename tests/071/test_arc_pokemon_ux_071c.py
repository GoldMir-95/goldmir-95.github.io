#!/usr/bin/env python3
"""071-C ARC/포켓몬 UI/UX 보완 회귀 테스트.

065~070-C(비교·프리셋·플래너 진단·희귀도·보유/즐겨찾기·DPS·최근 본·TOP 펼치기)와
겹치지 않는 부족점: ARC PvE 티어 분포 스트립(단일 티어 필터)·카드 보기·상세 딥링크,
포켓몬 타입 칩 그리드·상세 순위 앞뒤 이동·스피드 구간·빈 결과 단계 완화.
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

for token in ['id="tier-strip"', 'id="view-card"', "setTier", "setViewMode",
              "nexa:arc:view:v1", "copyWeaponLink", "#weapon-", 'class="wcard']:
    check(f"arc has {token}", token in arc)
for token in ['id="type-chips"', "setTypeChip", "detailNavHtml", "speedBand",
              "relaxRank", "타입 해제", "구간"]:
    check(f"pkm has {token}", token in pkm)
for name, html in [("arc", arc), ("pkm", pkm)]:
    layer = html.split("071-C", 1)[1].split("</style>")[0]
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
    check(f"{name} 071-C font floor", bool(sizes) and all(s >= 11.5 for s in sizes))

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
strip = a.eval("document.getElementById('tier-strip').innerHTML")
check("arc tier strip counts", "PvE 티어" in strip and strip.count("티어") >= 4 and "종</small>" in strip)
# S티어만: 행 수가 스트립 개수와 일치하고 전부 PvE S
a.eval("setTier('S')")
rows = a.eval("document.getElementById('wrows').innerHTML")
s_count = sum(1 for w in json.loads(re.search(r'id="arc-data"[^>]*>(.*?)</script>', arc, re.S).group(1))["weapons"] if w["pve"] == "S")
check("arc tier S filter", rows.count('class="wrow"') == s_count and s_count > 0)
check("arc tier active chip", "PvE S티어" in a.eval("document.getElementById('f-active').innerHTML"))
a.eval("setTier('S')")  # 다시 누르면 해제
check("arc tier toggle off", a.eval("document.getElementById('wrows').innerHTML").count('class="wrow"') == 26)
a.eval("setTier('A'); resetFilters()")
check("arc reset clears tier", a.eval("document.getElementById('wrows').innerHTML").count('class="wrow"') == 26)
# 카드 보기: 그리드·카드 수·머리글 숨김·저장, 비교/보유 버튼 유지
a.eval("setViewMode('card')")
rows = a.eval("document.getElementById('wrows').innerHTML")
check("arc card grid", rows.count('class="wcard rar-') == 26 and "wc-one" in rows
      and rows.count('class="cmpbtn"') == 26 and rows.count('class="ownbtn"') == 26)
check("arc card head hidden", a.eval("document.getElementById('wthead').style.display") == "none")
check("arc view persisted", a.eval("localStorage.getItem('nexa:arc:view:v1')") == "card")
check("arc view aria", a.eval("document.getElementById('view-card').getAttribute('aria-pressed')") == "true")
a.eval("setTier('S')")
check("arc card+filter", a.eval("document.getElementById('wrows').innerHTML").count('class="wcard rar-') == s_count)
a.eval("resetFilters(); setViewMode('list')")
check("arc back to list", a.eval("document.getElementById('wrows').innerHTML").count('class="wrow"') == 26
      and a.eval("document.getElementById('wthead').style.display") == "")
# 상세 딥링크
check("arc weapon link", a.eval("weaponLink('Anvil')").endswith("#weapon-anvil"))
a.eval("openDetail('Anvil')")
check("arc detail link btn", "상세 링크 복사" in a.eval("document.getElementById('modal-box').innerHTML"))
a.eval("closeModal()")

# --- 포켓몬 동작 ---
p = ctx_for(pkm, "pkm-data", "function renderArena")
chips = p.eval("document.getElementById('type-chips').innerHTML")
check("pkm type chips 18", chips.count("setTypeChip") == 18 and "드래곤<small>8</small>" in chips)
p.eval("setTypeChip('드래곤')")
rows = p.eval("document.getElementById('rank-rows').innerHTML")
check("pkm chip filters", "한카리아스" in rows and p.eval("document.getElementById('pk-type').value") == "드래곤")
check("pkm chip pressed", 'aria-pressed="true" aria-label="드래곤' in p.eval("document.getElementById('type-chips').innerHTML"))
p.eval("setTypeChip('드래곤')")  # 해제
check("pkm chip toggle off", p.eval("document.getElementById('pk-type').value") == ""
      and p.eval("document.getElementById('rank-rows').innerHTML").count('class="rrow-wrap"') == 10)
# select로 바꿔도 칩 동기화
p.eval("document.getElementById('pk-type').value='물'; renderRank()")
check("pkm select syncs chip", 'aria-pressed="true" aria-label="물' in p.eval("document.getElementById('type-chips').innerHTML"))
p.eval("resetRank()")
# 상세 앞뒤: 싱글 1위 누리레느 → 다음 2위 한카리아스, 앞은 비활성
p.eval("selectMon('primarina')")
detail = p.eval("document.getElementById('detail').innerHTML")
check("pkm detail nav first", "detail-nav" in detail and "2위 →" in detail and "한카리아스" in detail and "disabled" in detail)
p.eval("selectMon('garchomp')")
detail = p.eval("document.getElementById('detail').innerHTML")
check("pkm detail nav mid", "← 1위" in detail and "누리레느" in detail and "3위 →" in detail)
check("pkm speed band shown", "구간" in detail)
bands = p.eval("JSON.stringify(D.mons.map(function(m){return speedBand(m)}))")
check("pkm speed bands valid", all(b in bands for b in ["최고속 구간", "저속 구간"]))
# 빈 결과 단계 완화: 없는 검색어+타입 → 각각 해제 버튼
p.eval("document.getElementById('pk-q').value='없는포켓몬xyz'; document.getElementById('pk-type').value='드래곤'; renderRank()")
rows = p.eval("document.getElementById('rank-rows').innerHTML")
check("pkm empty relax buttons", "검색어 지우기" in rows and "드래곤 타입 해제" in rows and "전부 초기화" in rows)
p.eval("relaxRank('q')")
check("pkm relax q keeps type", "한카리아스" in p.eval("document.getElementById('rank-rows').innerHTML")
      and p.eval("document.getElementById('pk-type').value") == "드래곤")
p.eval("relaxRank('type')")
check("pkm relax type back top10", p.eval("document.getElementById('rank-rows').innerHTML").count('class="rrow-wrap"') == 10)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
