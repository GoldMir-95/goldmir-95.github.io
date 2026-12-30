#!/usr/bin/env python3
"""night-0330 /codes/ 보기 방식(추천·마감 임박·게임별) 회귀 테스트."""
import re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/codes/index.html").read_text(encoding="utf-8")
passed = failed = 0
def check(name, cond, extra=""):
    global passed, failed
    if cond: passed += 1; print(f"PASS {name}")
    else: failed += 1; print(f"FAIL {name} {extra}")

check("sort segment html", 'id="co-sort"' in HTML and 'data-sort="reco"' in HTML
      and 'data-sort="expiry"' in HTML and 'data-sort="game"' in HTML
      and "추천순" in HTML and "마감 임박순" in HTML and "게임별" in HTML)
check("sort persisted new key only", 'LS_SORT = "nexa:codes:sort"' in HTML)
check("existing keys unchanged", all(k in HTML for k in
      ["nexa:codes:used", "nexa:codes:game", "nexa:codes:fav",
       "nexa:codes:unusedonly", "nexa:codes:reportedExpired"]))
check("render uses sortByMode", "sortByMode(a, b, t)" in HTML and "mainRowsHtml(mainRows, t)" in HTML)
check("group head unused count", "co-group-head" in HTML and "co-group-unused" in HTML)
check("reset restores reco", 'state.sort = "reco"' in HTML)
check("segment no overflow css", ".co-sort button { flex: 1 1 0; min-width: 0;" in HTML)
layer = HTML.split("night-0330: 보기 방식", 1)[1].split("/* ---------------------------------------------------------- 복사", 1)[0] \
    if "night-0330: 보기 방식" in HTML else ""
check("no competitor brand", not re.search(r"op\.gg|lol\.ps|lolchess", layer, re.I))

def extract_fn(name):
    i = HTML.index(f"function {name}("); depth = 0
    for j in range(HTML.index("{", i), len(HTML)):
        depth += {"{": 1, "}": -1}.get(HTML[j], 0)
        if depth == 0: return HTML[i:j + 1]
    raise ValueError(name)

js = """
const SORT_MODES=["reco","expiry","game"];
const ORDER=["silver","genshin","wuwa","starrail","pokemon"];
let state={sort:"reco",used:{"genshin:USED":true}};
const isUsedId=c=>!!state.used[c.g+":"+c.code];
const CODE_DATA={sortTime:c=>c.t};
// 추천순 스텁: 상태등급(rank) 우선 — 실제 sortActive 계약의 대역
const sortActive=(a,b)=> (isUsedId(a)-isUsedId(b)) || (a.rank-b.rank) || (a.t-b.t);
""" + extract_fn("normalizeSort") + "\n" + extract_fn("sortByMode") + """
const assert=require('assert');
assert.strictEqual(normalizeSort("expiry"),"expiry");
assert.strictEqual(normalizeSort("bogus"),"reco");
assert.strictEqual(normalizeSort(null),"reco");
const rows=[
 {g:"starrail",code:"S1",rank:0,t:500},
 {g:"genshin",code:"G1",rank:1,t:100},   // 등급 낮지만 마감 임박
 {g:"genshin",code:"USED",rank:0,t:50},  // 사용 완료
 {g:"silver",code:"V1",rank:0,t:900},
];
const codes=a=>a.map(x=>x.code).join(",");
state.sort="reco";
assert.strictEqual(codes(rows.slice().sort((a,b)=>sortByMode(a,b))),"S1,V1,G1,USED");
state.sort="expiry"; // 등급 무시·마감순, 사용 완료는 아래
assert.strictEqual(codes(rows.slice().sort((a,b)=>sortByMode(a,b))),"G1,S1,V1,USED");
state.sort="game"; // silver→genshin(미사용 먼저)→starrail 연속 그룹
assert.strictEqual(codes(rows.slice().sort((a,b)=>sortByMode(a,b))),"V1,G1,USED,S1");
console.log("node ok");
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
    f.write(js); path = f.name
r = subprocess.run(["node", path], capture_output=True, text=True)
check("node sort logic", r.returncode == 0 and "node ok" in r.stdout, r.stderr[-400:])
print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
