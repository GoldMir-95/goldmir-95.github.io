#!/usr/bin/env python3
"""072-C ARC/포켓몬 UI/UX 보완 회귀 테스트.

065~071-C와 겹치지 않는 부족점: ARC 보유 진행·아직 없는 S·A, 맵 해금 요약·
해금된 맵만, 상세 앞뒤(현재 필터 순서), 포켓몬 상세 링크 복사, 타입 지형
클릭→랭킹 필터, 배틀팀 공통 약점 요약, 상성 피커 선택 동기화.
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

for token in ['id="owned-strip"', "renderOwnedStrip", "아직 없는 PvE S·A",
              'id="map-summary"', "toggleMapOpenOnly", "detailNavHtml", 'class="m-nav"']:
    check(f"arc has {token}", token in arc)
for token in ["monLink", "copyMonLink", "상세 링크 복사", "goTypeRank",
              "teamWeakHtml", "공개 멤버 기준", "lrow-btn"]:
    check(f"pkm has {token}", token in pkm)
for name, html in [("arc", arc), ("pkm", pkm)]:
    layer = html.split("072-C", 1)[1].split("</style>")[0]
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
    check(f"{name} 072-C font floor", bool(sizes) and all(s >= 11.5 for s in sizes))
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


arc_data = json.loads(re.search(r'id="arc-data"[^>]*>(.*?)</script>', arc, re.S).group(1))
W = arc_data["weapons"]
def w_label(w):
    return w.get("ko") or w["n"]

sa = [w for w in W if w["pve"] in "SA"]

# --- ARC 동작 ---
a = ctx_for(arc, "arc-data", "function toggleCmp")
strip = a.eval("document.getElementById('owned-strip').innerHTML")
check("arc owned strip 0/26", "0 / 26종 · 0%" in strip and "아직 없는 PvE S·A" in strip)
check("arc owned strip chips<=6", strip.count("openDetail") == min(6, len(sa)))
first_sa = sorted(sa, key=lambda w: ("SABCD".index(w["pve"]), -float(re.match(r"[\d.]+", w["dmg"]).group())))[0]
check("arc missing chip first is top S/A", (w_label(first_sa) + " · " + first_sa["pve"]) in strip)
a.eval(f"toggleOwned({json.dumps(first_sa['n'])})")
strip = a.eval("document.getElementById('owned-strip').innerHTML")
check("arc owned strip updates", "1 / 26종 · 4%" in strip and (w_label(first_sa) + " · ") not in strip)
a.eval(f"toggleOwned({json.dumps(first_sa['n'])})")
check("arc owned strip back", "0 / 26종" in a.eval("document.getElementById('owned-strip').innerHTML"))

# 상세 앞뒤: 기본 순서 2번째 무기 → 이전/다음 이름·위치
second = W[1]
a.eval(f"openDetail({json.dumps(second['n'])})")
modal = a.eval("document.getElementById('modal-box').innerHTML")
check("arc detail nav pos", "2 / 26" in modal and ("← 이전 " + w_label(W[0])) in modal and ("다음 → " + w_label(W[2])) in modal)
a.eval(f"openDetail({json.dumps(W[0]['n'])})")
modal = a.eval("document.getElementById('modal-box').innerHTML")
check("arc detail nav first disabled", "1 / 26" in modal and "disabled" in modal and "← 이전 없음" in modal)
# 필터 적용 시 그 목록 순서 기준
a.eval("setTier('S')")
s_list = [w for w in W if w["pve"] == "S"]
a.eval(f"openDetail({json.dumps(s_list[0]['n'])})")
modal = a.eval("document.getElementById('modal-box').innerHTML")
check("arc detail nav filtered", f"1 / {len(s_list)}" in modal and ("다음 → " + w_label(s_list[1])) in modal)
a.eval("closeModal(); resetFilters()")

# 맵 해금 요약·필터
check("arc map summary default", "최대 25판" in a.eval("document.getElementById('map-summary').textContent"))
a.eval("setMyRounds(10)")
check("arc map summary 10 rounds", a.eval("document.getElementById('map-summary').textContent")
      == "해금 2 / 7맵 · 다음 우주기지까지 2판")
a.eval("toggleMapOpenOnly()")
grid = a.eval("document.getElementById('map-grid').innerHTML")
check("arc map open only", grid.count('class="map-card"') == 2 and "Spaceport" not in grid
      and a.eval("document.getElementById('map-open-only').getAttribute('aria-pressed')") == "true")
a.eval("toggleMapOpenOnly(); setMyRounds(25)")
check("arc map all open", "전부 해금" in a.eval("document.getElementById('map-summary').textContent")
      and a.eval("document.getElementById('map-grid').innerHTML").count('class="map-card"') == 7)

# --- 포켓몬 동작 ---
p = ctx_for(pkm, "pkm-data", "function renderArena")
check("pkm mon link", p.eval("monLink('garchomp')").endswith("#mon-garchomp"))
p.eval("selectMon('garchomp')")
detail = p.eval("document.getElementById('detail').innerHTML")
check("pkm detail link btn", 'id="detail-link"' in detail and "상세 링크 복사" in detail
      and "copyMonLink('garchomp')" in detail)
# 피커 선택 동기화
picker = p.eval("document.getElementById('picker').innerHTML")
check("pkm picker pressed sync", 'data-k="garchomp" aria-pressed="true"' in picker
      and picker.count('aria-pressed="true"') == 1)
# 타입 지형 클릭 → 랭킹 필터
land = p.eval("document.getElementById('landscape').innerHTML")
check("pkm landscape buttons", land.count("goTypeRank") == 8 and "랭킹에서 보기" in land)
p.eval("setTab('type'); goTypeRank('드래곤')")
check("pkm landscape jump filters", p.eval("document.getElementById('pk-type').value") == "드래곤"
      and "한카리아스" in p.eval("document.getElementById('rank-rows').innerHTML")
      and p.eval("document.getElementById('view-rank').hidden") is False)
p.eval("resetRank()")
# 팀 공통 약점 요약: 카드 4개 전부, 계산값과 일치하는 한 팀 검증
teams = p.eval("document.getElementById('teams').innerHTML")
check("pkm team weak all cards", teams.count("공개 멤버 기준") == 4 and teams.count("team-weak") == 4)
pkm_data = json.loads(re.search(r'id="pkm-data"[^>]*>(.*?)</script>', pkm, re.S).group(1))
mons = {m["k"]: m for m in pkm_data["mons"]}
chart = pkm_data["chart"]
weak = {}
for k, _ in pkm_data["teams"][0]["members"]:
    m = mons[k]
    for atk in chart[m["t"][0]]:
        mul = 1
        for d in m["t"]:
            mul *= chart[d][atk]
        if mul > 1:
            weak[atk] = weak.get(atk, 0) + 1
danger = sorted([(t, n) for t, n in weak.items() if n >= 2], key=lambda x: -x[1])
expect = ("공통 약점 " + " · ".join(f"{t} {n}마리" for t, n in danger)) if danger else "겹치는 공통 약점 없음"
check("pkm team weak value", expect in teams)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
