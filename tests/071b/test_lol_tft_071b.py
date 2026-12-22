#!/usr/bin/env python3
"""071-B LoL/TFT 보완: 아군 시너지, 보유 유닛 덱 찾기·첫 재료 방향. (074: 선픽 안전→역할 유연 픽 전환, 아군 +1 제거)
기존 데이터만 재사용(새 수치 없음), 점수 공식은 화면에 표기."""
import json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
tft = (ROOT / "site/extra/tft/index.html").read_text()
lol = (ROOT / "site/extra/lol/index.html").read_text()
fails = []
def ck(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

for name, s, marks in [
    ("lol", lol, ['data-071b="ally-synergy"']),
    ("tft", tft, ['data-071b="unit-match"', 'data-071b="first-component"']),
]:
    ck(f"{name} 071-B 마커", "071-B" in s and all(m in s for m in marks))
    css = s[s.index("071-B:"):s.index("</style>", s.index("071-B:"))]
    sizes = [float(x) for x in re.findall(r"font-size:([\d.]+)px", css)]
    ck(f"{name} 신규 CSS 글자 하한 11.5px", sizes and min(sizes) >= 11.5)
    ck(f"{name} 터치 타깃 44px", "min-height:44px" in css)
    ck(f"{name} 390px 오버플로 방지 minmax(0/100%)", "minmax(min(" in css)

ck("lol 아군 공식·편집 표기", "내 힘든 상대를 쉬운 상대로 둔 아군 1명당 +3" in lol and "편집 추천 · 실경기 표본 아님" in lol)
ck("lol 선픽 안전 제거·역할 유연 패널 유지(074 통합)", "선픽 안전" not in lol and 'data-c074-panel="flex"' in lol)
ck("lol 역할 유연 공식 표기(074-C)", "담당 역할 축 수 ×3 + 편집 티어 점수(S+ 3 · S 2 · A 1)" in lol)
ck("tft 유닛 공식·출처 표기", "핵심 유닛(아이템 보유·3성 목표·캐리) 1명당 +3" in tft and "OP.GG 19.2 집계" in tft)
ck("tft 재료 개수 기준 표기", "같은 아이템에 2개면 2로 셈" in tft)

loldata = json.loads(re.search(r'id="lol-data"[^>]*>(.*?)</script>', lol, re.S).group(1))
tftdata = json.loads(re.search(r'id="tft-data"[^>]*>(.*?)</script>', tft, re.S).group(1))

def extract(s, start, end):
    return s[s.index(start):s.index(end, s.index(start))]

# LoL 순수 로직 실제 실행 (score=0 고정해 티어·id 순으로 결정적 검증)
slim = [{k: c[k] for k in ("id", "tier", "role", "counters")} for c in loldata["champs"]]
js = (
    extract(lol, "function b071AllyRank", "var b071Mine")
    + extract(lol, "function b071FlexRank", "function b071RenderFlex")
    + """
const champs = LOL.map(c => ({...c, score:0}));
const ally = b071AllyRank('Ashe', champs);
const flex = b071FlexRank(champs);
console.log(JSON.stringify({top5:ally.slice(0,5).map(r=>({id:r.id,score:r.score,cover:r.cover.map(x=>x.id)})),
  mineIn:ally.some(r=>r.id==='Ashe'), n:ally.length,
  flexTop:flex.slice(0,3).map(r=>({id:r.id,score:r.score})), flexAll2:flex.slice(0,2).every(r=>r.axisCount===2),
  unknown:b071AllyRank('Nope', champs)}));
"""
).replace("LOL", json.dumps(slim), 1)
out = subprocess.run(["node"], input=js, capture_output=True, text=True)
ck("lol node 실행", out.returncode == 0)
if out.returncode == 0:
    r = json.loads(out.stdout.strip().splitlines()[-1])
    ck("아군 후보 23명·본인 제외", r["n"] == 23 and r["mineIn"] is False)
    ck("아군 1순위 이즈리얼 +6 (브랜드·말파이트 커버)", r["top5"][0] == {"id": "Ezreal", "score": 6, "cover": ["Brand", "Malphite"]})
    ck("아군 점수 내림차순", all(r["top5"][i]["score"] >= r["top5"][i+1]["score"] for i in range(4)))
    ck("역할 유연 1순위 제이스 7점 (2축·A, 074-C)", r["flexTop"][0] == {"id": "Jayce", "score": 7})
    ck("역할 유연 상위 2명 전부 2축 담당", r["flexAll2"] is True)
    ck("없는 챔피언은 빈 결과", r["unknown"] == [])

# TFT 순수 로직 실제 실행
js2 = (
    extract(tft, "function b070CoreUnits", "function b070ContestRank")
    + extract(tft, "function b071UnitRank", "var b071Owned")
    + extract(tft, "function b071ComponentRank", "var b071Comp")
    + """
const unit = b071UnitRank(['애쉬','애니','룰루'], TFT.decks);
const comp = b071ComponentRank('bf', TFT.decks, TFT.items);
const none = b071UnitRank(['없는유닛'], TFT.decks);
console.log(JSON.stringify({unitTop:unit[0], unitSorted:unit.every((r,i)=>i===0||unit[i-1].score>=r.score),
  compTop3:comp.slice(0,3).map(r=>({id:r.id,count:r.count})),
  compSorted:comp.every((r,i)=>i===0||comp[i-1].count>=r.count), none}));
"""
).replace("TFT.decks", json.dumps(tftdata["decks"])).replace("TFT.items", json.dumps(tftdata["items"]))
out2 = subprocess.run(["node"], input=js2, capture_output=True, text=True)
ck("tft node 실행", out2.returncode == 0)
if out2.returncode == 0:
    r = json.loads(out2.stdout.strip().splitlines()[-1])
    ck("유닛 1순위 애쉬 덱 9점·핵심 3명 보유", r["unitTop"]["id"] == "ashe" and r["unitTop"]["score"] == 9
       and r["unitTop"]["coreHit"] == ["애쉬", "애니", "룰루"] and r["unitTop"]["missingCore"] == ["타릭"])
    ck("유닛 순위 내림차순", r["unitSorted"] is True)
    ck("BF 1순위 비에고 덱 재료 7개", r["compTop3"][0] == {"id": "viego", "count": 7})
    ck("재료 순위 내림차순", r["compSorted"] is True)
    ck("없는 유닛은 빈 결과", r["none"] == [])

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
