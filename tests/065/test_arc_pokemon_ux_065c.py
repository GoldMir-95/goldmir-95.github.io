#!/usr/bin/env python3
"""065-C ARC/포켓몬 UX 회귀 테스트.

감사: ARC는 필터 30여 개 칩에 초기화·티어 정렬이 없고 비교가 저장되지 않았으며,
포켓몬은 비교 자체가 없고 검색이 형식 목록(25/12종) 안에서만 됐고 랭킹 행
그리드가 자식 7개/열 6개로 어긋나 도구 칸이 눌려 있었다.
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

# --- 정적: ARC ---
for token in ['id="f-preset"', 'id="f-reset"', 'id="cmp-copy"', "setPreset",
              "resetFilters", "PvE티어순", "PvP티어순", "nexa:arc:cmp:v1",
              "cmp-scroll", "planWith", "같은 ' + esc(w.cls)"]:
    check(f"arc has {token}", token in arc)
check("arc chip touch >=36px", ".chip { min-height: 36px; }" in arc)

# --- 정적: 포켓몬 ---
for token in ['id="pk-cmp-tray"', 'id="pk-count"', 'id="pk-reset"', "togglePkCmp",
              "renderPkCmp", "nexa:pkm:cmp:v1", "nexa:pkm:party:v1", "statTotal",
              "종족값합순", "rrow-wrap", "detail-sum", "rate-row"]:
    check(f"pkm has {token}", token in pkm)
# 행 그리드: 자식 7개(rk·tier·art·nm·types·item·go) = 열 7개
m = re.search(r"\.rrow-wrap \.rrow \{[^}]*grid-template-columns: ([^;]+);", pkm)
check("pkm rrow grid 7 cols", bool(m) and len(m.group(1).split()) >= 7)
m2 = re.search(r"@media \(max-width: 760px\) \{\s*\.rrow-wrap \.rrow \{ grid-template-columns: ([^;]+);", pkm)
check("pkm rrow mobile grid 5 cols", bool(m2) and m2.group(1).strip() == "24px 28px 48px minmax(0, 1fr) minmax(0, .9fr)")
# 065-C 레이어 글자 하한 11.5px
for name, html in [("arc", arc), ("pkm", pkm)]:
    layer = html.split("065-C", 1)[1].split("</style>")[0]
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
    check(f"{name} 065-C font floor", all(s >= 11.5 for s in sizes))

# --- 동작 (quickjs) ---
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


# ARC 동작
a = ctx_for(arc, "arc-data", "function toggleCmp")
check("arc preset bar rendered", "초보 무난" in a.eval("document.getElementById('f-preset').innerHTML"))
a.eval("setPreset('pve')")
n_pve = int(a.eval("document.getElementById('wcount').textContent").split("/")[0])
check("arc preset pve filters", 0 < n_pve < 26)
check("arc reset visible when active", a.eval("document.getElementById('f-reset').hidden") is False)
a.eval("resetFilters()")
check("arc reset restores 26", a.eval("document.getElementById('wcount').textContent").startswith("26"))
check("arc reset hidden after reset", a.eval("document.getElementById('f-reset').hidden") is True)
a.eval("setSort('PvE티어순')")
first = a.eval("document.getElementById('wrows').innerHTML")
check("arc tier sort puts S first", 'tt s' in first.split('class="wrow"')[1])
a.eval("resetFilters(); toggleCmp('Anvil'); toggleCmp('Kettle')")
check("arc cmp persisted", json.loads(a.eval("localStorage.getItem('nexa:arc:cmp:v1')")) == ["Anvil", "Kettle"])
check("arc cmp tray scroll+remove", "cmp-scroll" in a.eval("document.getElementById('cmp-body').innerHTML")
      and "비교에서 빼기" in a.eval("document.getElementById('cmp-body').innerHTML"))
check("arc cmp copy shown for 2", a.eval("document.getElementById('cmp-copy').hidden") is False)
a.eval("openDetail('Anvil')")
modal = a.eval("document.getElementById('modal-box').innerHTML")
check("arc detail similar+planner+bar", "다른 무기" in modal and "로드아웃 주무기로" in modal and "stat-bar" in modal)
a.eval("setPreset('beginner')")
rows = a.eval("document.getElementById('wrows').innerHTML")
check("arc beginner preset only common/uncommon",
      "Epic" not in rows and "Legendary" not in rows and "Rare" not in rows)

# 포켓몬 동작
p = ctx_for(pkm, "pkm-data", "function renderArena")
check("pkm arena clickable", "상세 보기" in p.eval("document.getElementById('arena').innerHTML"))
check("pkm cmp empty hint", "＋비교" in p.eval("document.getElementById('pk-cmp-tray').innerHTML"))
# 싱글 목록 밖 포켓몬 검색 (번치코는 singles에 없음)
p.eval("document.getElementById('pk-q').value='번치코'; renderRank()")
rows = p.eval("document.getElementById('rank-rows').innerHTML")
check("pkm search covers all 42", "번치코" in rows)
check("pkm count shown", "42종 중 1종" in p.eval("document.getElementById('pk-count').textContent"))
check("pkm title switches to results", "결과" in p.eval("document.getElementById('rank-title').textContent"))
p.eval("resetRank()")
check("pkm reset back to TOP10", "TOP 10" in p.eval("document.getElementById('rank-title').textContent"))
p.eval("togglePkCmp('primarina'); togglePkCmp('garchomp'); togglePkCmp('heatran'); togglePkCmp('salamence')")
tray = p.eval("document.getElementById('pk-cmp-tray').innerHTML")
check("pkm cmp max3 oldest out", "3/3" in tray and "누리레느" not in tray and "보만다" in tray)
check("pkm cmp winner highlight", 'class="win"' in tray)
check("pkm cmp persisted", len(json.loads(p.eval("localStorage.getItem('nexa:pkm:cmp:v1')"))) == 3)
p.eval("setMode('double')")
check("pkm cmp follows mode", "더블 기준" in p.eval("document.getElementById('pk-cmp-tray').innerHTML"))
p.eval("setMode('single'); selectMon('garchomp')")
detail = p.eval("document.getElementById('detail').innerHTML")
check("pkm detail total+rate bars", "종족값 합" in detail and "600" in detail and "rate-row" in detail)
p.eval("document.getElementById('pk-sort').value='total'; renderRank()")
rows = p.eval("document.getElementById('rank-rows').innerHTML")
check("pkm total sort renders", rows.count('class="rrow-wrap"') == 20)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
