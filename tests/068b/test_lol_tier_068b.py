#!/usr/bin/env python3
"""068-B LoL 티어/랭킹 UX 회귀 테스트 (오프라인).

- 티어 배지 색상 구분(S+/S/A/B, 밝은 테마 AA 색), 티어 그룹 헤더+개수.
- 솔로 정렬 칩·편집 티어 필터 칩, 해시 딥링크(tier-s), 초기화.
- 검색 연동: 다른 포지션 이동 칩(검색어 유지), 초성 검색 유지.
- 수치 바: 승률 % 그대로+50% 눈금, PS·픽률·밴율은 전체 기준(필터 무관),
  편집 포지션은 수치 없이 편집 추천 구분 유지(날조 금지).
- 모바일 한 손: 포지션 5열 한 줄, 칩 44px, 가로 스크롤 칩 행, 글자 하한 11.5px.
- node 목 DOM으로 실제 렌더 실행.
"""
import json
import re
import shutil
import subprocess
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


lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
layer = lol[lol.index("/* ===== 068-B"):lol.index("</style>", lol.index("/* ===== 068-B"))]

# ---------- 구조·색상 ----------
for marker in ('id="solo-sort-chips"', 'id="solo-tier-filters"', 'id="solo-cross"',
               'data-068b="solo-tools"', 'class="tier-legend"',
               "window.setSoloTierF", "window.gotoSoloPos",
               "soloTierF: '전체'", "parts.push('tier-' + state.soloTierF.toLowerCase())"):
    check(f"marker {marker}", marker in lol)
for sel in ('.tier.b{', '.cp-tier[data-tier="S+"]', '.cp-tier[data-tier="A"]',
            '.solo-tier.is-s{', '.solo-tier.is-a{', '.solo-tier.is-b{',
            'html[data-theme="light"] .tier.s{', 'html[data-theme="light"] .solo-tier.is-b{',
            '.tier-group{', '.solo-cross button{'):
    check(f"css {sel}", sel in layer)
check("font floor 11.5", all(float(v) >= 11.5 for v in re.findall(r"font-size:\s*([0-9.]+)px", layer)))
check("mobile pos 5col one row", "grid-template-columns:repeat(5,minmax(0,1fr))" in layer)
check("cross chip 44px", ".solo-cross button{min-height:44px" in layer)
check("win bar 50 tick", 'data-metric="win"] .cbar{background:linear-gradient' in layer
      and "calc(50% - 1px)" in layer)
check("metric bar colors", all(f'data-metric="{m}"] .cbar i' in layer for m in ("win", "pick", "ban")))
check("no stat numbers in css layer", not re.search(r"승률|픽률|밴율", layer))

# ---------- node 목 DOM 실제 렌더 ----------
node = shutil.which("node")
m_data = re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', lol, re.S)
m_script = next((x for x in re.findall(r"<script>(.*?)</script>", lol, re.S)
                 if "function renderChampGrid" in x), None)
check("script extracted", bool(m_data and m_script))
if node and m_data and m_script:
    mock = r"""
    function __mkEl(id){return{id:id,textContent:"",innerHTML:"",value:"",hidden:false,style:{},dataset:{},_attrs:{},_listeners:{},focused:false,tabIndex:0,
      setAttribute:function(k,v){this._attrs[k]=String(v);if(k==="hidden")this.hidden=true;},
      getAttribute:function(k){return this._attrs[k]===undefined?null:this._attrs[k];},
      removeAttribute:function(k){delete this._attrs[k];},
      addEventListener:function(t,fn){(this._listeners[t]=this._listeners[t]||[]).push(fn);},
      focus:function(){this.focused=true;},
      classList:{_c:{},add:function(c){this._c[c]=true;},remove:function(c){delete this._c[c];},contains:function(c){return !!this._c[c];},toggle:function(c,f){if(f===undefined)f=!this._c[c];this._c[c]=!!f;return !!f;}},
      querySelector:function(){return null;},querySelectorAll:function(){return[];},scrollIntoView:function(){}};}
    var __els={};
    function __getEl(id){if(!__els[id])__els[id]=__mkEl(id);return __els[id];}
    var location={href:"http://127.0.0.1/lol/",hash:""};
    var history={replaceState:function(_s,_t,url){location.hash=String(url);}};
    var document={documentElement:{dataset:{theme:"light"}},body:{style:{},contains:function(){return false;}},
      getElementById:function(id){return __getEl(id);},querySelector:function(){return null;},
      querySelectorAll:function(){return[];},addEventListener:function(){},
      createElement:function(){return __mkEl("_"+Math.random());}};
    var window=globalThis; window.addEventListener=function(){};
    window.localStorage={getItem:function(){return null;},setItem:function(){},removeItem:function(){}};
    var setTimeout=function(){return 0;}; var clearTimeout=function(){};
    """
    js = mock + "\ndocument.getElementById('lol-data').textContent=" + json.dumps(m_data.group(1)) + ";\n" \
        + m_script + r"""
    const out={};
    const rows0=document.getElementById('tier-rows').innerHTML;
    out.tierRows=(rows0.match(/class="row"/g)||[]).length;
    out.tierGroups=(rows0.match(/class="tier-group"/g)||[]).length;
    out.cpTierColored=document.getElementById('champ-grid').innerHTML.includes('cp-tier" data-tier="S+"');
    const solo0=document.getElementById('solo-rows').innerHTML;
    out.soloRows=(solo0.match(/class="srow"/g)||[]).length;
    out.winBarAbs=solo0.includes('data-metric="win"')&&solo0.includes('width:52%'); /* 갱플랭크 승률 51.54→52? no: 51.54 반올림 없음 */
    out.winBarRaw=solo0.includes('width:51.54%');
    out.psBarTop=solo0.includes('width:100%');
    out.sortChips=document.getElementById('solo-sort-chips').innerHTML;
    out.tierChipsHiddenTop=document.getElementById('solo-tier-filters').hidden;
    /* 필터해도 바 기준 불변: 워윅만 검색해도 픽률 바는 전체 최고(잭스 8.34) 대비 */
    const soloQEl=document.getElementById('solo-q'); const fireQ=v=>soloQEl._listeners.input[0]({target:{value:v}}); fireQ('워윅');
    const soloF=document.getElementById('solo-rows').innerHTML;
    out.filteredPickBar=soloF.includes('width:20%'); /* 1.70/8.34=20% */
    out.crossFromTop=document.getElementById('solo-cross').innerHTML;
    resetSoloFilters();
    /* 편집 포지션: 그룹·티어 색·필터·해시 */
    setTab('solo'); setSoloPos('jungle');
    const jung=document.getElementById('solo-rows').innerHTML;
    out.jungGroups=(jung.match(/class="tier-group"/g)||[]).length;
    out.jungTierColors=['is-s','is-a','is-b'].every(c=>jung.includes('solo-tier '+c));
    out.jungNoPercent=!jung.includes('%');
    out.jungEditLabel=jung.includes('NEXA 편집 추천 · 실측 수치 없음');
    setSoloTierF('S');
    const jungS=document.getElementById('solo-rows').innerHTML;
    out.jungSRows=(jungS.match(/class="srow is-edit"/g)||[]).length;
    out.hashTier=location.hash;
    out.tierChips=document.getElementById('solo-tier-filters').innerHTML;
    /* 검색 연동: 정글에서 아리 검색 → 미드 칩, 이동해도 검색어 유지 */
    setSoloTierF('전체'); fireQ('아리');
    out.cross=document.getElementById('solo-cross').innerHTML;
    out.emptyHint=document.getElementById('solo-rows').innerHTML.includes('다른 포지션 칩');
    gotoSoloPos('mid');
    out.afterGoto={hash:location.hash,
      rows:(document.getElementById('solo-rows').innerHTML.match(/class="srow is-edit"/g)||[]).length,
      hasAhri:document.getElementById('solo-rows').innerHTML.includes('아리')};
    /* 초성 검색 */
    fireQ('ㅇㄹ');
    out.choseong=document.getElementById('solo-rows').innerHTML.includes('아리');
    resetSoloFilters();
    out.afterReset={hash:location.hash,rows:(document.getElementById('solo-rows').innerHTML.match(/class="srow"/g)||[]).length};
    console.log(JSON.stringify(out));
    """
    import tempfile, os
    fd, tmp = tempfile.mkstemp(suffix=".js"); os.write(fd, js.encode()); os.close(fd)
    try:
        r = subprocess.run([node, tmp], capture_output=True, text=True)
    finally:
        os.unlink(tmp)
    check("node render runs", r.returncode == 0)
    if r.returncode == 0:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        check("mayhem tier rows 24", o["tierRows"] == 24)
        check("mayhem tier groups S+/S/A", o["tierGroups"] == 3)
        check("cp tier data-tier colored", o["cpTierColored"] is True)
        check("solo top rows 10", o["soloRows"] == 10)
        check("win bar absolute %", o["winBarRaw"] is True)
        check("ps bar top=100", o["psBarTop"] is True)
        check("sort chips measured", all(x in o["sortChips"] for x in ("PS순", "승률순", "밴율순"))
              and 'aria-pressed="true"' in o["sortChips"])
        check("tier chips hidden on measured", o["tierChipsHiddenTop"] is True)
        check("pick bar basis fixed under filter", o["filteredPickBar"] is True)
        check("jungle groups 3", o["jungGroups"] == 3)
        check("jungle tier colors s/a/b", o["jungTierColors"] is True)
        check("jungle no percent numbers", o["jungNoPercent"] is True)
        check("jungle edit label kept", o["jungEditLabel"] is True)
        check("tier filter S rows", o["jungSRows"] == 3)
        check("hash tier deep link", "tier-s" in o["hashTier"] and "pos-jungle" in o["hashTier"])
        check("tier chips counts", "S 티어<small>3</small>" in o["tierChips"])
        check("cross chip to mid ahri", "미드 · 아리" in o["cross"] and "gotoSoloPos('mid')" in o["cross"])
        check("empty hint points to cross", o["emptyHint"] is True)
        check("goto keeps query + finds ahri", o["afterGoto"]["rows"] >= 1 and o["afterGoto"]["hasAhri"] is True
              and "pos-mid" in o["afterGoto"]["hash"])
        check("choseong search", o["choseong"] is True)
        check("reset clears all", o["afterReset"]["rows"] == 10 and "pos-" not in o["afterReset"]["hash"])
    else:
        print(r.stderr[:3000])
else:
    print("SKIP node render (node 없음)")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
