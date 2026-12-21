#!/usr/bin/env python3
"""072-B LoL/TFT 보완: 상황별 아이템 역찾기·증강 역찾기(LoL),
덱 피벗(전환)·증강 역찾기(TFT). 기존 데이터만 재사용(새 수치 없음),
편집 추천·집계 출처는 화면에 표기."""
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
    ("lol", lol, ['data-072b="situational"', 'data-072b="aug-reverse"']),
    ("tft", tft, ['data-072b="pivot"', 'data-072b="aug-reverse"']),
]:
    ck(f"{name} 072-B 마커", "072-B" in s and all(m in s for m in marks))
    css = s[s.index("072-B:"):s.index("</style>", s.index("072-B:"))]
    sizes = [float(x) for x in re.findall(r"font-size:([\d.]+)px", css)]
    ck(f"{name} 신규 CSS 글자 하한 11.5px", sizes and min(sizes) >= 11.5)
    ck(f"{name} 터치 타깃 44px", "min-height:44px" in css)
    ck(f"{name} 390px 오버플로 방지 minmax(0/100%)", "minmax(min(" in css)

ck("lol 상황템 편집 표기", "실경기 구매율이 아니며" in lol and "상황 아이템(NEXA 편집 추천, 패치 26.24)" in lol)
ck("lol 증강 역찾기 정직 표기", "점수가 매겨진 증강 7종만 역찾기가 됩니다" in lol
   and "나머지 증강은 챔피언별 점수가 없어 순위를 만들지 않았습니다" in lol)
ck("tft 피벗 공식·출처 표기", "겹치는 핵심 유닛 1명당 +3" in tft and "평균 등수(OP.GG 19.2 집계)" in tft)
ck("tft 증강 역찾기 기준 표기", "덱별 추천 증강 목록에 이 증강이 들어간 덱만" in tft
   and "증강 자체의 강함 순위가 아닙니다" in tft)

loldata = json.loads(re.search(r'id="lol-data"[^>]*>(.*?)</script>', lol, re.S).group(1))
tftdata = json.loads(re.search(r'id="tft-data"[^>]*>(.*?)</script>', tft, re.S).group(1))

def extract(s, start, end):
    return s[s.index(start):s.index(end, s.index(start))]

# LoL 순수 로직 실제 실행
slim = [{k: c[k] for k in ("id", "tier", "bestAug", "augScores", "situational")}
        for c in loldata["champs"]]
js = (
    extract(lol, "function b072Situations", "var b072Sit")
    + extract(lol, "function b072AugChamps", "var b072Aug")
    + """
const CH = DATA;
const sits = b072Situations(CH);
const g = b072Situational('암살자가 붙을 때', CH);
const aug = b072AugChamps('보석 건틀릿', CH);
console.log(JSON.stringify({sitsTop:sits.slice(0,3), nsit:sits.length,
  total:sits.reduce((a,s)=>a+s.count,0),
  g:g.map(x=>({item:x.item,n:x.champs.length,first:x.champs[0]})),
  augTop:aug.slice(0,4), naug:aug.length,
  augSorted:aug.every((r,i)=>i===0||aug[i-1].score>=r.score),
  none:b072AugChamps('없는증강', CH), unknownSit:b072Situational('없는상황', CH)}));
""".replace("DATA", json.dumps(slim), 1)
)
out = subprocess.run(["node"], input=js, capture_output=True, text=True)
ck("lol node 실행", out.returncode == 0)
if out.returncode == 0:
    r = json.loads(out.stdout.strip().splitlines()[-1])
    ck("상황 13종·총 72건(24명×3)", r["nsit"] == 13 and r["total"] == 72)
    ck("최다 상황 암살자 18명", r["sitsTop"][0] == {"when": "암살자가 붙을 때", "count": 18})
    ck("암살자 상황 존야 10명·수호 천사 8명",
       r["g"] == [{"item": "존야의 모래시계", "n": 10, "first": "Ahri"},
                  {"item": "수호 천사", "n": 8, "first": "Ashe"}])
    ck("보석 건틀릿 24명 전원 점수 보유", r["naug"] == 24)
    ck("보석 건틀릿 1순위 루시안 97점·본인 1순위 증강",
       r["augTop"][0] == {"id": "Lucian", "score": 97, "tier": "S", "isBest": True})
    ck("증강 역찾기 점수 내림차순", r["augSorted"] is True)
    ck("없는 증강·상황은 빈 결과", r["none"] == [] and r["unknownSit"] == [])

# TFT 순수 로직 실제 실행
js2 = (
    extract(tft, "function b070CoreUnits", "function b070ContestRank")
    + extract(tft, "function b072PivotRank", "var b072From")
    + extract(tft, "function b072AugDecks", "var b072Aug=")
    + """
const piv = b072PivotRank('ashe', DECKS);
const aug = b072AugDecks('길을 내라', DECKS);
const list = b072AugList(DECKS);
console.log(JSON.stringify({pivTop:piv.slice(0,3).map(r=>({id:r.id,score:r.score,
    items:r.sharedItems.length,units:r.sharedUnits})),
  npiv:piv.length, fromIn:piv.some(r=>r.id==='ashe'),
  pivSorted:piv.every((r,i)=>i===0||piv[i-1].score>=r.score),
  aug:aug.map(r=>r.id), listTop:list.slice(0,3), nlist:list.length,
  none:b072AugDecks('없는증강', DECKS), unknown:b072PivotRank('nope', DECKS)}));
""".replace("DECKS", json.dumps(tftdata["decks"]))
)
out2 = subprocess.run(["node"], input=js2, capture_output=True, text=True)
ck("tft node 실행", out2.returncode == 0)
if out2.returncode == 0:
    r = json.loads(out2.stdout.strip().splitlines()[-1])
    ck("애쉬 덱 피벗 후보 10덱·본인 제외", r["npiv"] == 10 and r["fromIn"] is False)
    ck("피벗 1순위 진 덱 6점(아이템 6종 재활용)",
       r["pivTop"][0] == {"id": "jhin", "score": 6, "items": 6, "units": []})
    ck("피벗 점수 내림차순", r["pivSorted"] is True)
    ck("길을 내라 5덱 티어·평균등수순", r["aug"] == ["ashe", "jhin", "qiyana", "draven", "viego"])
    ck("덱별 추천 증강 44종·최다 길 내라 5덱",
       r["nlist"] == 44 and r["listTop"][0] == {"name": "길을 내라", "count": 5})
    ck("없는 증강·덱은 빈 결과", r["none"] == [] and r["unknown"] == [])

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
