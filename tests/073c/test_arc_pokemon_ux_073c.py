#!/usr/bin/env python3
"""073-C ARC/포켓몬 UI/UX 보완 회귀 테스트.

064~072-C와 겹치지 않는 부족점만: ARC 플래너 프리셋 슬롯 3개·공유 링크,
ARC 카드 상대 무기 역찾기(편집 추천), 한 탄창 총피해(전탄 명중 가정),
포켓몬 파티 공유 링크, 파티 공격 커버리지(자속 기준), 상세 스피드 대결.
새 수치는 만들지 않는다 — 전부 기존 데이터에서 계산한다.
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

for token in ['id="plan-slots"', 'id="plan-share"', "saveSlot", "loadSlot",
              "planLink", "counterWeapons", "상대 무기 · 편집 추천",
              "magDmgOf", "한 탄창 총피해", "탄창피해순"]:
    check(f"arc has {token}", token in arc)
for token in ["partyLink", "copyPartyLink", "applyPartyHash", "partyCoverage",
              "공격 커버리지(자속 기준)", "speedDuel", "스피드 대결"]:
    check(f"pkm has {token}", token in pkm)
for name, html in [("arc", arc), ("pkm", pkm)]:
    layer = html.split("073-C", 1)[1].split("</style>")[0]
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
    check(f"{name} 073-C font floor", bool(sizes) and all(s >= 11.5 for s in sizes))
    check(f"{name} unofficial notice kept", "비공식" in html)

try:
    import quickjs
except ImportError:
    print("SKIP quickjs 없음 — 동작 검증 생략")
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)

MOCK = r"""
function __mkEl(id){return{id:id,textContent:"",innerHTML:"",value:"",hidden:false,options:{length:0},
 style:{},dataset:{},_attrs:{},_listeners:{},children:[],
 classList:{_c:{},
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
var location={hash:"",href:"http://127.0.0.1/arc/"};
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


def ctx_for(html, data_id, marker, hash_=""):
    data = re.search(rf'<script id="{data_id}" type="application/json">(.*?)</script>', html, re.S)
    script = next(s for s in re.findall(r"<script>(.*?)</script>", html, re.S) if marker in s)
    ctx = quickjs.Context()
    ctx.eval(MOCK)
    if hash_:
        ctx.eval(f"location.hash = {json.dumps(hash_)};")
    ctx.eval(f"document.getElementById('{data_id}').textContent = {json.dumps(data.group(1))};")
    ctx.eval(script)
    return ctx


arc_data = json.loads(re.search(r'id="arc-data"[^>]*>(.*?)</script>', arc, re.S).group(1))
W = {w["n"]: w for w in arc_data["weapons"]}

# --- ARC 동작 ---
a = ctx_for(arc, "arc-data", "function toggleCmp")
slots = a.eval("document.getElementById('plan-slots').innerHTML")
check("arc slots 3 empty", slots.count("plan-slot") == 3 and slots.count("현재 세팅 저장") == 3)
# 기본 세팅(Ferro+Stitcher)을 슬롯 1에 저장 → 주무기 바꾼 뒤 불러오기 복원
a.eval("saveSlot(0)")
slots = a.eval("document.getElementById('plan-slots').innerHTML")
check("arc slot saved summary", "Ferro + Stitcher" in slots and "불러오기" in slots)
a.eval("document.getElementById('pl-w1').value='Anvil'; onPlan()")
check("arc plan changed", a.eval("document.getElementById('pl-w1').value") == "Anvil")
check("arc slot load restores", a.eval("loadSlot(0)") is True
      and a.eval("document.getElementById('pl-w1').value") == "Ferro")
a.eval("clearSlot(0)")
check("arc slot cleared", "Ferro + Stitcher" not in a.eval("document.getElementById('plan-slots').innerHTML"))
check("arc load empty slot false", a.eval("loadSlot(0)") is False)
# 공유 링크: 현재 세팅 인코딩 → 새 컨텍스트에서 해시로 복원
link = a.eval("planLink()")
check("arc plan link hash", "#plan=" in link and "Ferro" in link)
a2 = ctx_for(arc, "arc-data", "function toggleCmp", hash_="#" + link.split("#", 1)[1])
check("arc shared plan restored", a2.eval("document.getElementById('pl-w1').value") == "Ferro"
      and a2.eval("document.getElementById('view-planner').hidden") is False)
# 잘못된 공유 값은 거부 (없는 무기)
bad = "#plan=" + json.dumps({"aug": "loot1", "shield": "light", "w1": "Nope",
                              "w2": "Stitcher", "ammo": 10, "q": [], "map": "Dam Battlegrounds"})
a3 = ctx_for(arc, "arc-data", "function toggleCmp", hash_=bad)
check("arc bad shared plan rejected", a3.eval("document.getElementById('pl-w1').value") == "Ferro")
# 한 탄창 총피해 = 피해×탄창
for name in ["Ferro", "Tempest", "Torrente"]:
    w = W[name]
    expect = round(float(re.match(r"[\d.]+", w["dmg"]).group())
                   * float(re.match(r"[\d.]+", w["mag"]).group()) * 10) / 10
    check(f"arc magDmg {name}", a.eval(f"magDmgOf({json.dumps(w)})") == expect)
a.eval("openDetail('Tempest')")
check("arc detail mag dmg", "한 탄창 총피해" in a.eval("document.getElementById('modal-box').innerHTML")
      and "전탄 명중 가정" in a.eval("document.getElementById('modal-box').innerHTML"))
a.eval("closeModal(); setSort('탄창피해순')")
rows = a.eval("document.getElementById('wrows').innerHTML")
best = max(W.values(), key=lambda w: float(re.match(r"[\d.]+", w["dmg"]).group())
           * float(re.match(r"[\d.]+", w["mag"]).group()))
check("arc mag dmg sort first", rows.index(best["n"]) < rows.index("Ferro"))
a.eval("resetFilters()")
# 상대 무기: 카드마다 3칩, 공략 문구에 이름 있으면 포함, 거대는 장갑 관통만
grid = a.eval("document.getElementById('arc-grid').innerHTML")
check("arc counter chips all cards", grid.count("arc-counter") == 26
      and grid.count("상대 무기 · 편집 추천") == 26)
queen = next(x for x in arc_data["arc"] if x["n"] == "Queen")
cw = json.loads(a.eval(f"JSON.stringify(counterWeapons({json.dumps(queen)}).map(function(w){{return w.n;}}))"))
check("arc queen counters armor-hi SA", len(cw) == 3 and all(
    W[n]["ammo"] in ("heavy", "energy", "launcher") and W[n]["pve"] in "SA" for n in cw))
shredder = next(x for x in arc_data["arc"] if x["n"] == "Shredder")
cw2 = json.loads(a.eval(f"JSON.stringify(counterWeapons({json.dumps(shredder)}).map(function(w){{return w.n;}}))"))
check("arc named weapon in tip first", "Hullcracker" in shredder["tip"] and cw2[0] == "Hullcracker")

# --- 포켓몬 동작 ---
p = ctx_for(pkm, "pkm-data", "function renderArena")
pkm_data = json.loads(re.search(r'id="pkm-data"[^>]*>(.*?)</script>', pkm, re.S).group(1))
mons = {m["k"]: m for m in pkm_data["mons"]}
chart = pkm_data["chart"]
types = [t["ko"] for t in pkm_data["types"]]
# 파티 공유 링크 왕복
check("pkm party link", p.eval("partyLink(['garchomp','primarina','nope'])")
      .endswith("#party=garchomp,primarina"))
p2 = ctx_for(pkm, "pkm-data", "function renderArena", hash_="#party=garchomp,primarina")
check("pkm shared party restored",
      p2.eval("document.getElementById('party-0').value") == "garchomp"
      and p2.eval("document.getElementById('party-1').value") == "primarina"
      and p2.eval("document.getElementById('view-team').hidden") is False)
check("pkm bad party hash rejected", p.eval("applyPartyHash('party=nope')") is False)
# 공격 커버리지 계산 일치 (자속 기준)
sel = [mons["garchomp"], mons["primarina"]]
atk = {t for m in sel for t in m["t"]}
covered = [d for d in types if any(chart[d][a_] >= 2 for a_ in atk)]
cov = json.loads(p.eval("JSON.stringify(partyCoverage([MON.garchomp,MON.primarina]))"))
check("pkm coverage value", cov["covered"] == covered
      and len(cov["covered"]) + len(cov["uncovered"]) == 18)
result = p2.eval("document.getElementById('party-result').innerHTML")
check("pkm coverage rendered", f"공격 커버리지(자속 기준)" in result
      and f"<b>{len(covered)} / 18</b>" in result and 'id="party-share"' in result)
# 스피드 대결: 싱글 목록 기준 계산 일치 + 상세 렌더
prim = mons["primarina"]
singles = pkm_data["singles"]
faster = [k for k in singles if k != "primarina" and mons[k]["s"][5] > prim["s"][5]]
duel = json.loads(p.eval("JSON.stringify({total:speedDuel(MON.primarina).total,"
                         "slower:speedDuel(MON.primarina).slower,"
                         "faster:speedDuel(MON.primarina).faster.map(m=>m.k)})"))
check("pkm speed duel value", duel["total"] == len(singles) - 1
      and len(duel["faster"]) == len(faster)
      and duel["slower"] == duel["total"] - len(faster) - len(
          [k for k in singles if k != "primarina" and mons[k]["s"][5] == prim["s"][5]]))
p.eval("selectMon('primarina')")
detail = p.eval("document.getElementById('detail').innerHTML")
check("pkm speed duel rendered", "스피드 대결 (싱글 목록)" in detail
      and f"{len(singles) - 1}마리 중" in detail and "나보다 빠름" in detail)
fastest = max((mons[k] for k in faster), key=lambda m: m["s"][5])
check("pkm speed duel fastest chip", f"{fastest['ko']} {fastest['s'][5]}" in detail)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
