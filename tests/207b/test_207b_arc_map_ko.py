#!/usr/bin/env python3
"""207-B D: ARC Raiders 맵 카드 공식 한글명(m.ko) 전면 반영 회귀 테스트.

- renderMaps() 카드 제목 <strong> = m.ko, 영문 m.n 은 <small> 병기
- 해금 요약의 다음 맵도 nextMap.ko 로 통일
- m.ko 가 없는 맵은 영문만 (날조 금지) — 현재 데이터는 7맵 전부 ko 존재
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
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
data = json.loads(re.search(r'id="arc-data"[^>]*>(.*?)</script>', arc, re.S).group(1))
maps = data["maps"]

# --- 데이터 실존 확인 (날조 금지) ---
check("maps count 7", len(maps) == 7)
check("every map has non-empty ko", all(isinstance(m.get("ko"), str) and m["ko"].strip() for m in maps))
check("ko names distinct", len({m["ko"] for m in maps}) == len(maps))
check("ko differs from en", all(m["ko"] != m["n"] for m in maps))

# --- 정적: renderMaps 소스 ---
render = arc.split("function renderMaps()", 1)[1].split("function renderArcCats", 1)[0]
check("card title uses ko with en fallback", "<strong>' + esc(m.ko || m.n) + '</strong>'" in render)
check("en name in small", "' <small>' + esc(m.n) + '</small>'" in render)
check("no english-only title left", "<strong>' + esc(m.n) + '</strong>'" not in render)
check("summary nextMap ko", "(nextMap.ko || nextMap.n)" in render and "nextMap.n + '까지'" not in render)
check("no duplicate ko badge", '<span class="badge">' not in render)
check("small style present", ".map-body small {" in arc)

# --- 동작: node 하네스로 실제 스크립트 실행 ---
if not shutil.which("node"):
    print("SKIP node 없음 — 동작 검증 생략")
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
var NXS={portrait:function(o){return '<span class="nxs">'+o.name+'</span>';}};
"""
script = next(s for s in re.findall(r"<script>(.*?)</script>", arc, re.S) if "function renderMaps" in s)
raw_data = re.search(r'<script id="arc-data" type="application/json">(.*?)</script>', arc, re.S).group(1)
probe = r"""
var out={};
out.grid=document.getElementById('map-grid').innerHTML;
out.summaryDefault=document.getElementById('map-summary').textContent;
setMyRounds(10);
out.summary10=document.getElementById('map-summary').textContent;
setMyRounds(0);
out.summary0=document.getElementById('map-summary').textContent;
setMyRounds(25);
out.summary25=document.getElementById('map-summary').textContent;
console.log(JSON.stringify(out));
"""
js = MOCK + f"\ndocument.getElementById('arc-data').textContent={json.dumps(raw_data)};\n" + script + probe
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(js)
    path = f.name
res = subprocess.run(["node", path], capture_output=True, text=True)
check("node harness runs", res.returncode == 0)
if res.returncode != 0:
    print(res.stderr[-2000:])
else:
    out = json.loads(res.stdout.strip().splitlines()[-1])
    grid = out["grid"]
    check("7 map cards", grid.count('class="map-card"') == 7)
    for m in maps:
        check(f"title ko {m['ko']}", f"<strong>{m['ko']}</strong>" in grid)
        check(f"small en {m['n']}", f"<small>{m['n']}</small>" in grid)
        check(f"no en title {m['n']}", f"<strong>{m['n']}</strong>" not in grid)
    check("summary 10 rounds ko next", out["summary10"] == "해금 2 / 7맵 · 다음 우주기지까지 2판")
    check("summary 0 rounds ko next", out["summary0"] == "해금 1 / 7맵 · 다음 파묻힌 도시까지 8판")
    check("summary all open", "전부 해금" in out["summary25"])
    check("summary no english next", "Spaceport" not in out["summary10"] and "Buried City" not in out["summary0"])

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
