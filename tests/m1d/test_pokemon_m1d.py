#!/usr/bin/env python3
"""M1-D 포켓몬 챔피언스: 13 배율 그룹 목록 / 14 팀 매트릭스 / 15 공유 정제 /
16 싱글·더블·특수 폼 데이터 정합성 감사.

16 원칙: 수치를 만들지 않는다. 내부 대조로 확인되는 불일치를 목록화해
EXPECTED 에 고정한다 — 새 불일치가 생기거나 기존 것이 고쳐지면 이 테스트가
실패해 목록 갱신을 강제한다. 메가 플래그 3종(heatran/latios/dragonite)은
페이지 안 mega 표·나이트 근거로만 맞췄다.
"""
import json, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / "site/extra/pokemon/index.html").read_text(encoding="utf-8")
D = json.loads(re.search(r'id="pkm-data"[^>]*>(.*?)</script>', HTML, re.S).group(1))
MONS = {m["k"]: m for m in D["mons"]}
TYPES = [t["ko"] for t in D["types"]]
passed = failed = 0

def check(name, cond, extra=""):
    global passed, failed
    if cond: passed += 1; print(f"PASS {name}")
    else: failed += 1; print(f"FAIL {name} {extra}")

# ---- 13: 독립 페이지용 화면(새 URL 없음, 배율 그룹 목록만) ----
check("13 bucket list container", 'id="calc-buckets"' in HTML and "calc-buckets" in HTML)
check("13 no new pokemon page file",
      sorted(p.name for p in (ROOT / "site/extra/pokemon").iterdir()) == ["index.html"])
layer = HTML.split("M1-D 포켓몬", 1)[1].split("</style>")[0]
sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
check("13/14 font floor 11.5", bool(sizes) and all(s >= 11.5 for s in sizes))
for tok in ["partyMatrix", "받을 곳 없음", "partyShareText", "copyPartyShare",
            "공유 링크·문구에는 포켓몬 이름과 타입만"]:
    check(f"has {tok}", tok in HTML)
check("unofficial/image notice kept", "비공식" in HTML and "삭제 요청 시 즉시 제거" in HTML)

# ---- 16: 구조 불변식 (여기는 전부 통과해야 함) ----
check("16 types 18 unique", len(TYPES) == 18 == len(set(TYPES)))
check("16 chart complete", all(D["chart"][d].get(a) in (0, 0.5, 1, 2)
                               for d in TYPES for a in TYPES))
check("16 mon keys/names unique", len(MONS) == len(D["mons"]) ==
      len({m["ko"] for m in D["mons"]}))
check("16 mon types/stats valid", all(
    1 <= len(m["t"]) <= 2 and len(set(m["t"])) == len(m["t"]) and
    all(t in TYPES for t in m["t"]) and len(m["s"]) == 6 and
    all(isinstance(v, int) and v > 0 for v in m["s"]) for m in D["mons"]))
check("16 list keys exist", all(k in MONS for k in D["singles"] + D["doubles"]))
check("16 singles rank = position", all(MONS[k].get("sr") == i + 1
                                        for i, k in enumerate(D["singles"])))
check("16 mega flag where stone/table exists", all(
    MONS[k].get("mega") for k, *_ in D["mega"]))

def audit():
    out = []
    for i, k in enumerate(D["doubles"]):
        m = MONS[k]
        if m.get("dr") != i + 1: out.append(f"doubles-rank-missing:{k}")
        if "dp" not in m: out.append(f"doubles-dp-missing:{k}")
        if not m.get("dit"): out.append(f"doubles-dit-missing:{k}")
        if not m.get("dmv"): out.append(f"doubles-dmv-missing:{k}")
    for k in D["singles"]:
        if "sp" not in MONS[k]: out.append(f"singles-sp-missing:{k}")
    for m in D["mons"]:
        k = m["k"]
        if m.get("it") and m["it"] == m.get("dit"): out.append(f"it-eq-dit:{k}")
        if k not in D["singles"] and k not in D["doubles"]:
            out.append(f"in-neither-list:{k}")
        if "sr" in m and k not in D["singles"]: out.append(f"sr-outside-singles:{k}")
        if not m.get("it"): out.append(f"empty-it:{k}")
        if not m.get("mv"): out.append(f"empty-mv:{k}")
        if "%" not in m.get("ab", ""): out.append(f"ab-no-pct:{k}")
        if "form" not in m and k in ("floette", "basculegion"):
            out.append(f"form-unlabelled:{k}")
    for k, stone, sg, db in D["mega"]:
        m = MONS[k]
        if dict(m.get("it", [])).get(stone) != sg:
            out.append(f"mega-single-vs-it:{k}")
        if dict(m.get("dit", [])).get(stone) != db:
            out.append(f"mega-double-vs-dit:{k}")
    for row in D["items"]:
        exp = [f"{a} {b}%" for a, b in MONS[row[0]].get("it", [])]
        if row[1:] != exp: out.append(f"items-mismatch:{row[0]}")
    ko = {m["ko"]: m for m in D["mons"]}
    for n, v in D["comm"]:
        if n not in ko: out.append(f"comm-not-in-mons:{n}")
        elif ko[n].get("sp") != v: out.append(f"comm-vs-sp:{n}")
    for sec in ("up", "down"):
        for n, *_ in D["risers"][sec]:
            if n not in ko: out.append(f"risers-not-in-mons:{n}")
    for t in D["teams"]:
        if len(t["members"]) < 6:
            out.append(f"team-partial:{t['rating']}:{len(t['members'])}")
    if [t["rating"] for t in D["teams"]] != sorted(
            (t["rating"] for t in D["teams"]), reverse=True):
        out.append("teams-rating-order")
    # 텍스트에만 있는 특수 폼 (mons/mega 표에 없음)
    for name in ("메가라티아스", "메가싸리용"):
        if name in HTML: out.append(f"text-only-mega-form:{name}")
    if "영원의 꽃" in HTML: out.append("text-only-form-note:floette")
    return sorted(out)

EXPECTED = sorted("""
doubles-rank-missing:staraptor doubles-rank-missing:charizard
doubles-dp-missing:staraptor doubles-dp-missing:charizard
doubles-dit-missing:staraptor doubles-dit-missing:charizard
doubles-dmv-missing:staraptor doubles-dmv-missing:charizard
doubles-dit-missing:kingambit doubles-dit-missing:regidrago
doubles-dmv-missing:froslass doubles-dmv-missing:kingambit
doubles-dmv-missing:regidrago doubles-dmv-missing:sneasler
doubles-dmv-missing:whimsicott
singles-sp-missing:archaludon singles-sp-missing:corviknight
singles-sp-missing:basculegion singles-sp-missing:gliscor
singles-sp-missing:gengar singles-sp-missing:gholdengo
singles-sp-missing:cinderace singles-sp-missing:greninja
it-eq-dit:whimsicott it-eq-dit:sneasler
in-neither-list:raichu in-neither-list:incineroar in-neither-list:farigiraf
in-neither-list:ceruledge in-neither-list:floette in-neither-list:dragapult
in-neither-list:absol in-neither-list:blaziken in-neither-list:chesnaught
in-neither-list:krookodile in-neither-list:dondozo
sr-outside-singles:ceruledge sr-outside-singles:dondozo
empty-it:mimikyu empty-it:corviknight empty-it:latias empty-it:lucario
empty-it:charizard empty-it:gliscor empty-it:gengar empty-it:gyarados
empty-it:metagross empty-it:cinderace empty-it:greninja empty-it:staraptor
empty-it:ceruledge empty-it:floette empty-it:dragapult empty-it:absol
empty-it:blaziken empty-it:chesnaught empty-it:krookodile empty-it:dondozo
empty-mv:chesnaught empty-mv:krookodile
ab-no-pct:chesnaught ab-no-pct:krookodile
form-unlabelled:floette form-unlabelled:basculegion
mega-single-vs-it:raichu mega-single-vs-it:froslass mega-single-vs-it:heatran
mega-double-vs-dit:golisopod mega-double-vs-dit:salamence
mega-double-vs-dit:raichu mega-double-vs-dit:dragonite mega-double-vs-dit:latios
items-mismatch:golisopod
comm-not-in-mons:드닐레이브 comm-vs-sp:브리두라스
risers-not-in-mons:마기라스 risers-not-in-mons:가디안 risers-not-in-mons:쟝고
team-partial:2203:4 team-partial:2081:4 team-partial:2054:5 team-partial:2055:3
teams-rating-order
text-only-mega-form:메가라티아스 text-only-mega-form:메가싸리용
text-only-form-note:floette
""".split())
got = audit()
print(f"\n[16 audit] 불일치 {len(got)}건")
for x in got: print(" -", x)
check("16 audit == known list (새 불일치 없음)", got == EXPECTED,
      f"extra={sorted(set(got)-set(EXPECTED))} missing={sorted(set(EXPECTED)-set(got))}")

# ---- 14/15 동작: node 로 실제 함수 실행 ----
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
const COLOR=Object.fromEntries(D.types.map(t=>[t.ko,t.color]));
const MON=Object.fromEntries(D.mons.map(m=>[m.k,m]));
const typeChip=t=>t;
const location={{href:'https://example.test/pokemon/?utm=secret&x=1#old'}};
{extract_fn('multiplier')}
{extract_fn('partyKeys')}
{extract_fn('partyLink')}
{extract_fn('partyShareText')}
{extract_fn('partyMatrix')}
const assert=require('assert');
// 13: 배율 그룹 합 = 18, 누리레느(물·페어리) 전기/풀 x2, 드래곤 x0
const m=multiplier('물','페어리');
assert.strictEqual(Object.keys(m).length,18);
assert.strictEqual(m['전기'],2); assert.strictEqual(m['드래곤'],0);
// 15: 쿼리 제거, 중복·무효·7번째 제거
assert.strictEqual(partyLink(['garchomp','garchomp','nope','primarina']),
  'https://example.test/pokemon/#party=garchomp,primarina');
const txt=partyShareText(['garchomp','primarina']);
assert.ok(txt.includes('한카리아스(드래곤·땅)')); assert.ok(!txt.includes('utm'));
assert.strictEqual(partyShareText(['nope']),'');
// 14: 한카리아스+망나뇽 얼음 약점 2 (둘 다 x4), 받을 곳 없음 조건
const rows=partyMatrix([MON.garchomp,MON.dragonite]);
const ice=rows.find(r=>r.atk==='얼음');
assert.deepStrictEqual([ice.weak,ice.x4,ice.resist,ice.immune],[2,2,0,0]);
assert.ok(rows.every((r,i)=>i===0||rows[i-1].weak>=r.weak));
console.log('node ok');
"""
with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
    f.write(js); path = f.name
r = subprocess.run(["node", path], capture_output=True, text=True)
check("14/15 node behavior", r.returncode == 0 and "node ok" in r.stdout,
      r.stderr[-500:])

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
