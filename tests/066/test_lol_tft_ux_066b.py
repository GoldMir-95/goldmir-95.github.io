#!/usr/bin/env python3
"""066-B LoL/TFT UX 회귀 테스트 (오프라인, 065-B와 비중복 영역).

- TFT: 아이템 검색/정렬/카운트/사용처 배지, 계산기 한 재료 미리보기(8종),
  증강 검색/정렬/카운트, 덱별 증강 행에서 덱 상세 열기, '/' 검색 포커스.
- LoL: 증강 칩 카운트·픽률 바·비교기 상태 표시·무결과 초기화,
  솔로 카운트/지표 바/최고값 강조/PS 1위 차이, LCK 승률 바,
  모달 이전/다음(티어·점수 순)+←/→, '/' 검색 포커스.
- 순수 로직(useCount·hitsT·champOrder)은 node로 실제 실행해 검증.
- 066-B CSS 레이어에 글자 하한(11.5px) 미만 font-size가 없다.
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


def extract_fn(src, name):
    i = src.index(f"function {name}(")
    j = src.index("{", i)
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    raise ValueError(name)


def layer(src):
    i = src.index("066-B")
    return src[i:src.index("</style>", i)]


tft = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
tdata = json.loads(re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', tft, re.S).group(1))
ldata = json.loads(re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', lol, re.S).group(1))

# ---------- TFT 구조 ----------
for marker in ('id="item-q"', 'id="item-sort"', 'id="item-count"', 'id="item-reset"',
               'id="aug-q"', 'id="aug-sort"', 'id="aug-count"', 'id="aug-reset"',
               'oninput="setItemQ(this.value)"', 'oninput="setAugQ(this.value)"',
               'onclick="resetItemFilters()"', 'onclick="resetAugFilters()"',
               "window.setItemQ", "window.resetAugFilters", "co-next", "data-next-k",
               "메타 덱 없음", "data-fit-deck", "useCount", "hitsT"):
    check(f"tft marker {marker}", marker in tft)
check("tft items 36 / components 8", len(tdata["items"]) == 36 and len(tdata["components"]) == 8)
check("tft augments 20 (프리즘 13·골드 7)",
      len(tdata["augments"]) == 20
      and sum(a["g"] == "프리즘" for a in tdata["augments"]) == 13
      and sum(a["g"] == "골드" for a in tdata["augments"]) == 7)
check("tft '/' shortcut maps tabs", "{ decks: 'deck-q', items: 'item-q', aug: 'aug-q' }" in tft)
check("tft 066 CSS font floor", all(float(x) >= 11.5 for x in re.findall(r"font-size:\s*([\d.]+)px", layer(tft))))

# ---------- LoL 구조 ----------
for marker in ('id="solo-count"', 'id="solo-reset"', 'onclick="resetSoloFilters()"',
               'onclick="resetAugFilters()"', "pick-bar", "비교기에 있음 · 보기",
               "PS 1위와", "wr-bar", "m-pager", "data-pager", "champOrder", "pagerChamp",
               "window.resetSoloFilters"):
    check(f"lol marker {marker}", marker in lol)
check("lol augments 83 (골드 31·프리즘 28·실버 24)",
      len(ldata["augments"]) == 83
      and {g: sum(a["grade"] == g for a in ldata["augments"]) for g in ("골드", "프리즘", "실버")}
      == {"골드": 31, "프리즘": 28, "실버": 24})
check("lol solo 10 / lck 6", len(ldata["solo"]) == 10 and len(ldata["lck"]) == 6)
check("lol '/' shortcut maps tabs",
      "{ mayhem: 'champ-q', roster: 'roster-q', augments: 'aug-q', solo: 'solo-q' }" in lol)
check("lol arrow pager guard", "state.modal && !typing" in lol)
check("lol 066 CSS font floor", all(float(x) >= 11.5 for x in re.findall(r"font-size:\s*([\d.]+)px", layer(lol))))

# ---------- node 순수 로직 ----------
node = shutil.which("node")
if node:
    js = f"""
const D = {json.dumps(tdata, ensure_ascii=False)};
var _useMap = null;
{extract_fn(tft, 'useCount')}
{extract_fn(tft, 'qNorm')}
{extract_fn(tft, 'choseongT')}
{extract_fn(tft, 'hitsT')}
const CHO_T = ['ㄱ','ㄲ','ㄴ','ㄷ','ㄸ','ㄹ','ㅁ','ㅂ','ㅅ','ㅆ','ㅇ','ㅈ','ㅉ','ㅊ','ㅋ','ㅌ','ㅍ','ㅎ'];
const out = {{}};
out.gargoyle = useCount('가고일 돌갑옷');
out.unused = D.items.filter(i => useCount(i.n) === 0).length;
out.usedKinds = D.items.filter(i => useCount(i.n) > 0).length;
out.cho = hitsT('ㄱㄴㄱ', ['구인수의 격노검']);
out.choMiss = hitsT('ㄱㄴㄱ', ['쇼진의 창']);
out.space = hitsT('격노 검', ['구인수의 격노검']);
out.emptyQ = hitsT('', ['아무거나']);
// 아이템 정렬: 많이 쓰는 순 1위
out.topItem = D.items.slice().sort((x,y)=>useCount(y.n)-useCount(x.n))[0].n;
// 증강 정렬: 티어순이면 S가 먼저, 이름순 검증
const rank = {{S:0,A:1}};
const byTier = D.augments.slice().sort((x,y)=>(rank[x.t]-rank[y.t])||(x.n<y.n?-1:1));
out.augFirstTier = byTier[0].t; out.augSCount = byTier.filter(a=>a.t==='S').length;
out.augTierOrdered = byTier.slice(0,10).every(a=>a.t==='S') && byTier.slice(10).every(a=>a.t==='A');
// 한 재료 미리보기: 재료마다 완성 8종 전부 존재
out.previewCounts = D.components.map(c => D.components.filter(o =>
  D.items.some(i => (i.a===c.k&&i.b===o.k)||(i.a===o.k&&i.b===c.k))).length);
console.log(JSON.stringify(out));
"""
    # CHO_T is referenced by choseongT; declaration order in JS: const after fn is fine (called later)
    r = subprocess.run([node], input=js, capture_output=True, text=True)
    check("node tft runs", r.returncode == 0)
    if r.returncode == 0:
        o = json.loads(r.stdout)
        check("useCount 가고일 돌갑옷 = 12", o["gargoyle"] == 12)
        check("unused items 10 / used 26", o["unused"] == 10 and o["usedKinds"] == 26)
        check("choseong search hits/miss", o["cho"] and not o["choMiss"])
        check("space-insensitive search", o["space"] and o["emptyQ"])
        check("top used item", o["topItem"] == "가고일 돌갑옷")
        check("aug tier sort S first x10", o["augFirstTier"] == "S" and o["augSCount"] == 10 and o["augTierOrdered"])
        check("preview 8 outcomes per component", o["previewCounts"] == [8] * 8)

    js2 = f"""
const D = {json.dumps(ldata, ensure_ascii=False)};
{extract_fn(lol, 'champScore')}
{extract_fn(lol, 'champOrder')}
const order = champOrder();
const out = {{ names: order.map(c=>c.name), tiers: order.map(c=>c.tier),
  soloTop: Math.max(...D.solo.map(r=>r.ps)),
  wr: D.lck.map(t=>Math.round(t.w/(t.w+t.l)*100)),
  maxPick: Math.max(...D.augments.map(a=>a.pick)) }};
console.log(JSON.stringify(out));
"""
    r = subprocess.run([node], input=js2, capture_output=True, text=True)
    check("node lol runs", r.returncode == 0)
    if r.returncode == 0:
        o = json.loads(r.stdout)
        check("champOrder 24명(067-A 확장)", len(o["names"]) == 24)
        check("champOrder S+ 먼저", o["tiers"][:3] == ["S+", "S+", "S+"] and o["tiers"][-1] == "A")
        check("solo top PS 56.17", abs(o["soloTop"] - 56.17) < 1e-9)
        check("lck win rates", o["wr"] == [100, 50, 50, 50, 33, 0])
        check("aug max pick 8.0", o["maxPick"] == 8.0)
else:
    print("SKIP node logic (node 없음)")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
