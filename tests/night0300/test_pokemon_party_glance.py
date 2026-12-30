#!/usr/bin/env python3
"""night-0300 포켓몬 챔피언스: 내 파티 한눈 요약(공통 약점 TOP·받을 곳 없는
약점·공격 커버·최속) 회귀 테스트.

기존 상성표(partyMatrix)·자속 커버리지(partyCoverage) 파생만 쓰는지,
빈 파티/1마리 경계와 대표 파티(한카리아스+망나뇽: 얼음 ×4 공통 약점)를
node 로 실제 함수를 실행해 검증한다. 새 수치·미확인 표기 없음.
"""
import json, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/pokemon/index.html").read_text(encoding="utf-8")
D = json.loads(re.search(r'id="pkm-data"[^>]*>(.*?)</script>', HTML, re.S).group(1))
passed = failed = 0

def check(name, cond, extra=""):
    global passed, failed
    if cond: passed += 1; print(f"PASS {name}")
    else: failed += 1; print(f"FAIL {name} {extra}")

# ---- 정적: CSS 타일(모바일 2x2)·결과 맨 앞 삽입·폰트 하한 ----
check("glance css grid 4col", ".party-glance { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr))" in HTML)
check("glance css mobile 2col", "@media (max-width: 720px) { .party-glance { grid-template-columns: repeat(2, minmax(0, 1fr)); } }" in HTML)
check("glance rendered first in party result",
      "box.innerHTML=partyGlanceHtml(sel)+`<b>${sel.map(m=>m.ko)" in HTML)
layer = HTML.split("night-0300 파티 한눈 요약", 1)[1].split("122-B", 1)[0]
sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
check("glance font floor 11.5", bool(sizes) and all(s >= 11.5 for s in sizes), str(sizes))
check("no competitor brand in glance", not re.search(r"op\.gg|lol\.ps|lolchess", layer, re.I))

def extract_fn(name):
    i = HTML.index(f"function {name}(")
    depth = 0
    for j in range(HTML.index("{", i), len(HTML)):
        depth += {"{": 1, "}": -1}.get(HTML[j], 0)
        if depth == 0: return HTML[i:j + 1]
    raise ValueError(name)

js = f"""
const D={json.dumps(D, ensure_ascii=False)};
const TYPES=D.types.map(t=>t.ko);
const MON=Object.fromEntries(D.mons.map(m=>[m.k,m]));
const typeChip=t=>'['+t+']';
{extract_fn('partyCoverage')}
{extract_fn('partyMatrix')}
{extract_fn('partyGlance')}
{extract_fn('partyGlanceHtml')}
const assert=require('assert');
// 빈 파티: 요약 없음
assert.strictEqual(partyGlance([]),null);
assert.strictEqual(partyGlanceHtml([]),'');
// 1마리: 공통 약점 집계 안 함(빈 top/exposed), 최속=본인
const one=partyGlance([MON.garchomp]);
assert.deepStrictEqual([one.count,one.top.length,one.exposed.length],[1,0,0]);
assert.deepStrictEqual(one.fastest,{{ko:'한카리아스',speed:102}});
assert.ok(partyGlanceHtml([MON.garchomp]).includes('2마리부터 집계'));
// 한카리아스+망나뇽: 얼음 약점 2마리·둘 다 ×4·받을 곳 없음, 최속 한카리아스 102
const g=partyGlance([MON.garchomp,MON.dragonite]);
assert.strictEqual(g.top[0].atk,'얼음');
assert.deepStrictEqual([g.top[0].weak,g.top[0].x4],[2,2]);
assert.ok(g.exposed.includes('얼음'));
assert.ok(g.top.length<=3 && g.top.every(r=>r.weak>=2));
assert.ok(g.cover>0 && g.cover<=g.coverTotal && g.coverTotal===18);
assert.deepStrictEqual(g.fastest,{{ko:'한카리아스',speed:102}});
// HTML: 4타일 라벨·aria·미확인 없음
const html=partyGlanceHtml([MON.garchomp,MON.dragonite]);
for(const s of ['aria-label="파티 한눈 요약"','공통 약점 TOP','받을 곳 없는 약점',
                '공격 커버 (자속)','최속 멤버','[얼음]','2마리 · ×4 2'])
  assert.ok(html.includes(s),s);
assert.ok(!html.includes('미확인'));
assert.strictEqual((html.match(/class="pg/g)||[]).length,4);
console.log('node ok');
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(js); path = f.name
r = subprocess.run(["node", path], capture_output=True, text=True)
check("glance node behavior", r.returncode == 0 and "node ok" in r.stdout, r.stderr[-500:])

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
