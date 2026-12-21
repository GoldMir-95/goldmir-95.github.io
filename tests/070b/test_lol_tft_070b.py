#!/usr/bin/env python3
"""070-B LoL/TFT 보완: 포지션×티어 한눈표, 상대 카운터 픽, 솔로 밴/꿀픽,
TFT 겹치는 덱 피하기, 덱 한 판 메모 복사. 기존 데이터만 재사용(새 수치 없음)."""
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
    ("lol", lol, ['data-070b="pos-tier-matrix"', 'data-070b="counter-pick"', 'data-070b="solo-picks"']),
    ("tft", tft, ['data-070b="contest"', 'data-070b="deck-memo"']),
]:
    ck(f"{name} 070-B 마커", "070-B" in s and all(m in s for m in marks))
    css = s[s.index("070-B:"):s.index("</style>", s.index("070-B:"))]
    sizes = [float(x) for x in re.findall(r"font-size:([\d.]+)px", css)]
    ck(f"{name} 신규 CSS 글자 하한 11.5px", sizes and min(sizes) >= 11.5)
    ck(f"{name} 터치 타깃 44px", "min-height:44px" in css)

ck("lol 카운터 편집 추천 표기", "편집 추천 · 실경기 표본 아님" in lol and "쉬운 상대 1명당 +2" in lol)
ck("lol 솔로 실측/편집 구분 표기", "밴율 높은 순 · LOL.PS 실측" in lol and "편집 판단" in lol)
ck("tft 겹침 기준·출처 표기", "핵심 유닛 = 아이템을 드는 유닛" in tft and "OP.GG 19.2 집계" in tft)
ck("tft 메모 버튼 연결", "b070DeckMemo(d)" in tft and "메모 복사됨" in tft)

loldata = json.loads(re.search(r'id="lol-data"[^>]*>(.*?)</script>', lol, re.S).group(1))
tftdata = json.loads(re.search(r'id="tft-data"[^>]*>(.*?)</script>', tft, re.S).group(1))

def extract(s, start, end):
    return s[s.index(start):s.index(end, s.index(start))]

# LoL 순수 로직 실제 실행
slim = {"champs": [{k: c[k] for k in ("id", "tier", "positions", "counters")} for c in loldata["champs"]],
        "solo": loldata["solo"]}
js = (
    extract(lol, "function b070Matrix", "function b070RenderMatrix")
    + extract(lol, "function b070CounterRank", "function b070RenderCounter")
    + extract(lol, "function b070SoloPicks", "function b070RenderSoloPicks")
    + """
const champs = LOL.champs.map(c => ({id:c.id, tier:c.tier, positions:c.positions, counters:c.counters, score:90}));
const matrix = b070Matrix(champs, ['탑','정글','미드','원딜','서폿']);
const counter = b070CounterRank(['Malphite','Brand'], champs);
const solo = b070SoloPicks(LOL.solo);
console.log(JSON.stringify({matrix, top3:counter.slice(0,3).map(r=>({id:r.id,score:r.score})),
  ashe:counter.find(r=>r.id==='Ashe').score, enemyIn:counter.some(r=>r.id==='Brand'), solo}));
"""
).replace("LOL", json.dumps(slim), 1)
js = js.replace("LOL.solo", json.dumps(slim["solo"]))
out = subprocess.run(["node"], input=js, capture_output=True, text=True)
ck("lol node 실행", out.returncode == 0)
if out.returncode == 0:
    r = json.loads(out.stdout.strip().splitlines()[-1])
    m = {x["pos"]: x for x in r["matrix"]}
    ck("한눈표 원딜 9명(S+3·S4·A2)", m["원딜"]["total"] == 9 and m["원딜"]["tiers"] == {"S+": 3, "S": 4, "A": 2})
    ck("한눈표 정글 3명", m["정글"]["total"] == 3)
    ck("카운터 1순위 이즈리얼 +4 (말파·브랜드 둘 다 쉬움)", r["top3"][0] == {"id": "Ezreal", "score": 4})
    ck("카운터 애쉬 -6 (둘 다 힘듦)", r["ashe"] == -6)
    ck("상대 본인은 후보 제외", r["enemyIn"] is False)
    ck("밴할 3 = 갱플·이렐·말파", r["solo"]["ban"] == ["Gangplank", "Irelia", "Malphite"])
    ck("저밴 꿀픽 1순위 워윅", r["solo"]["honey"][0] == "Warwick")

# TFT 순수 로직 실제 실행
js2 = (
    extract(tft, "function b070CoreUnits", "function b070RenderContest")
    + extract(tft, "function b070DeckMemo", "/* ---------------- 탭")
    + """
const rank = b070ContestRank(['ashe'], TFT.decks);
const memo = b070DeckMemo(TFT.decks[0]);
console.log(JSON.stringify({top3:rank.slice(0,3), takenIn:rank.some(r=>r.id==='ashe'),
  sorted:rank.every((r,i)=>i===0||rank[i-1].overlap.length<=r.overlap.length), memo}));
"""
).replace("TFT.decks", json.dumps(tftdata["decks"]))
out2 = subprocess.run(["node"], input=js2, capture_output=True, text=True)
ck("tft node 실행", out2.returncode == 0)
if out2.returncode == 0:
    r = json.loads(out2.stdout.strip().splitlines()[-1])
    ck("겹침 순위 오름차순 정렬", r["sorted"] is True)
    ck("선택한 덱 본인 제외", r["takenIn"] is False)
    ck("1순위 핵심 유닛 겹침 0", r["top3"][0]["overlap"] == [])
    memo = r["memo"]
    d0 = tftdata["decks"][0]
    ck("메모에 덱명·캐리·구성원·출처", all(x in memo for x in [d0["name"], d0["carry"], "구성원", "OP.GG 19.2 집계", "코어 순서"]))
    ck("메모에 캐리 아이템", all(it in memo for it in d0["units"][0]["items"]))

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
