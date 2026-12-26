#!/usr/bin/env python3
"""073-B LoL/TFT 보완: 섹션 빠른 이동, 핵심 아이템 역찾기(LoL),
덱 성향 그래프(TFT). 기존 데이터만 재사용(새 수치 없음),
편집 추천·집계 출처·편집 해석은 화면에 표기."""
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
    ("lol", lol, ['data-073b="quick-nav"', 'data-073b="core-reverse"']),
    ("tft", tft, ['data-073b="quick-nav"', 'data-073b="deck-style"']),
]:
    ck(f"{name} 073-B 마커", "073-B" in s and all(m in s for m in marks))
    css = s[s.index("073-B:"):s.index("</style>", s.index("073-B:"))]
    sizes = [float(x) for x in re.findall(r"font-size:([\d.]+)px", css)]
    ck(f"{name} 신규 CSS 글자 하한 11.5px", sizes and min(sizes) >= 11.5)
    ck(f"{name} 터치 타깃 44px", "min-height:44px" in css)
    ck(f"{name} 빠른 이동 가로 스크롤(390px 오버플로 방지)",
       "overflow-x:auto" in css and "white-space:nowrap" in css)

# 빠른 이동 앵커가 실제로 존재하는지 (죽은 점프 방지)
for name, s in [("lol", lol), ("tft", tft)]:
    jumps = re.findall(r"(?:d068Jump|b073Jump)\('([^']+)'\)", s)
    ck(f"{name} 빠른 이동 앵커 전부 존재",
       bool(jumps) and all(f'id="{j}"' in s for j in jumps))
ck("lol 롤토체스 교차 링크", 'href="{{BASE}}/tft/"' in lol)
ck("tft 증바람 교차 링크", 'href="{{BASE}}/lol/"' in tft)
ck("lol 핵심템 편집 표기", "실경기 구매율·승률이 아니며" in lol
   and "24챔피언 기본 빌드(NEXA 편집 추천, 패치 26.24)" in lol)
ck("tft 성향 편집 해석·출처 표기", "성향 이름은 중앙값 기준 NEXA 편집 해석" in tft
   and "19.2 메타 집계(2026-12-26 확인)" in tft)

loldata = json.loads(re.search(r'id="lol-data"[^>]*>(.*?)</script>', lol, re.S).group(1))
tftdata = json.loads(re.search(r'id="tft-data"[^>]*>(.*?)</script>', tft, re.S).group(1))

def extract(s, start, end):
    return s[s.index(start):s.index(end, s.index(start))]

# LoL 순수 로직 실제 실행
slim = [{k: c[k] for k in ("id", "tier", "builds")} for c in loldata["champs"]]
js = (
    extract(lol, "function b073CoreItems", "function b073CoreChamps")
    + extract(lol, "function b073CoreChamps", "var b073Core")
    + """
const CH = DATA;
const items = b073CoreItems(CH);
const rabadon = b073CoreChamps('라바돈의 죽음모자', CH);
const ie = b073CoreChamps('무한의 대검', CH);
console.log(JSON.stringify({
  nItems: items.length, top: items[0], second: items[1],
  total: items.reduce((a, x) => a + x.count, 0),
  rabadonN: rabadon.length, rabadonSlots: [...new Set(rabadon.map(r => r.slot))],
  ieFirst: ie[0], ieN: ie.length,
  none: b073CoreChamps('없는아이템', CH),
}));
""".replace("DATA", json.dumps(slim), 1)
)
out = subprocess.run(["node"], input=js, capture_output=True, text=True)
ck("lol node 실행", out.returncode == 0)
if out.returncode == 0:
    r = json.loads(out.stdout.strip().splitlines()[-1])
    ck("핵심템 38종·등장 합계 72(24명×코어3)", r["nItems"] == 38 and r["total"] == 72)
    ck("최다 핵심템 라바돈 8명·전원 3코어",
       r["top"]["item"] == "라바돈의 죽음모자" and r["top"]["count"] == 8
       and r["top"]["slots"] == [0, 0, 8] and r["rabadonN"] == 8
       and r["rabadonSlots"] == [3])
    ck("무한의 대검 6명·야스오만 2코어로 먼저",
       r["second"]["item"] == "무한의 대검" and r["ieN"] == 6
       and r["ieFirst"] == {"id": "Yasuo", "slot": 2, "tier": "A"})
    ck("없는 아이템은 빈 결과", r["none"] == [])

# TFT 순수 로직 실제 실행
slim_t = [{k: d[k] for k in ("id", "name", "carry", "tier", "tempo", "stats")}
          for d in tftdata["decks"]]
js = (
    extract(tft, "function b073DeckPoints", "function b073Median")
    + extract(tft, "function b073Median", "function b073Quadrant")
    + extract(tft, "function b073Quadrant", "var B073_GROUPS")
    + """
const pts = b073DeckPoints(DATA);
const medAvg = b073Median(pts.map(p => p.avg));
const medTop4 = b073Median(pts.map(p => p.top4));
const groups = {};
pts.forEach(p => { const q = b073Quadrant(p, medAvg, medTop4);
  (groups[q] = groups[q] || []).push(p.id); });
console.log(JSON.stringify({n: pts.length, medAvg, medTop4, groups,
  ashe: pts.find(p => p.id === 'ashe'),
  medianEven: b073Median([1, 2, 3, 4]), medianEmpty: String(b073Median([]))}));
""".replace("DATA", json.dumps(slim_t), 1)
)
out = subprocess.run(["node"], input=js, capture_output=True, text=True)
ck("tft node 실행", out.returncode == 0)
if out.returncode == 0:
    r = json.loads(out.stdout.strip().splitlines()[-1])
    ck("덱 11종 전부 점으로 변환", r["n"] == 11)
    # 126-A: 2026-12-26 OP.GG 동기화 스냅샷 기준 값
    ck("중앙값 평균 등수 4.34·순방률 53.4",
       abs(r["medAvg"] - 4.34) < 1e-9 and abs(r["medTop4"] - 53.4) < 1e-9)
    ck("안정 상위권 5덱(애쉬 포함)",
       sorted(r["groups"]["stable-top"]) == ["ashe", "draven", "jhin", "kayle", "qiyana"])
    ck("1등 지향 비에고·순방 안정 모데카이저·리스크 4덱",
       r["groups"]["first-place"] == ["viego"]
       and r["groups"]["safe-top4"] == ["morde"]
       and len(r["groups"]["risky"]) == 4)
    ck("애쉬 수치 원본 그대로(4.17·58.0)",
       r["ashe"]["avg"] == 4.17 and r["ashe"]["top4"] == 58.0)
    ck("중앙값 짝수·빈 입력 처리",
       r["medianEven"] == 2.5 and r["medianEmpty"] == "NaN")

print(f"\n{('실패 ' + str(len(fails)) + '건: ' + ', '.join(fails)) if fails else '전부 통과'}")
sys.exit(1 if fails else 0)
