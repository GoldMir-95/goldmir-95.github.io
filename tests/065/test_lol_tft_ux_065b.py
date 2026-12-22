#!/usr/bin/env python3
"""065-B LoL/TFT UX 회귀 테스트 (오프라인).

- TFT: 검색·티어/운영 필터 칩(카운트)·정렬 4종·최대 3덱 비교·행 정보 밀도
  (순위/운영/캐리/3성 배지/지표 바/최고값 강조)·모바일 픽률 표시.
- LoL: 칩 카운트·카드 위 정렬 칩·카드 순위/점수/1순위 증강·티어표 증강 점수·
  도감 역할 카운트/공식 지표 정렬/카드 지표/티어 배지.
- 정렬·필터 순수 로직은 node로 실제 실행해 검증(node 없으면 건너뜀).
- 065-B CSS 레이어에 글자 하한(11.5px) 미만 font-size가 없다.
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
    """function name(...) { ... } 를 중괄호 균형으로 추출."""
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


def layer_065(src):
    i = src.index("065-B")
    return src[i:src.index("</style>", i)]


tft = (ROOT / "site/extra/tft/index.html").read_text(encoding="utf-8")
lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
tdata = json.loads(re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', tft, re.S).group(1))
ldata = json.loads(re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', lol, re.S).group(1))

# ---------- TFT 구조 ----------
for marker in ('id="deck-q"', 'id="tier-filters"', 'id="tempo-filters"', 'id="deck-sort"',
               'id="deck-count"', 'id="deck-reset"', 'id="deck-compare"',
               'value="avg"', 'value="top4"', 'value="pick"',
               "window.setDeckQ", "window.setDeckSort", "window.resetDeckFilters",
               "window.toggleCompare", "window.clearCompare",
               'class="dk-cmp"', "dk-meta", "dk-star", "dk-bar", "dc-table"):
    check(f"tft marker {marker}", marker in tft)
check("tft 모바일 픽률 숨김 규칙 제거", ".deck .dk-pick { display: none; }" not in tft)
check("tft 비교 최대 3덱 제한", "state.compare.length < 3" in tft)
check("tft 특성 칩 카운트", "chipHtml(t, n, state.trait === t" in tft)
check("tft 특성 최대 3개 +N", "d.traits.slice(0, 3)" in tft and "d.traits.length - 3" in tft)

decks = tdata["decks"]
check("tft 덱 11종", len(decks) == 11)
check("tft S 5 · A 6", sum(d["tier"] == "S" for d in decks) == 5
      and sum(d["tier"] == "A" for d in decks) == 6)
check("tft 운영 분포", {t: sum(d["tempo"] == t for d in decks)
      for t in ("리롤", "패스트 8", "슬로우 롤", "표준형")}
      == {"리롤": 5, "패스트 8": 4, "슬로우 롤": 1, "표준형": 1})
check("tft 전 덱 운영·캐리·지표 보유",
      all(d["tempo"] and d["carry"] and d["stats"]["avg"] and d["stats"]["top4"]
          and d["stats"]["pick"] for d in decks))

# ---------- LoL 구조 ----------
for marker in ('id="sort-chips"', 'id="roster-sort"', 'value="diff"', 'value="atk"',
               'value="def"', 'value="mag"', "cp-rank", "cp-meta", "aug-score",
               "roster-info", "window.setRosterSort", "window.clearRoster"):
    check(f"lol marker {marker}", marker in lol)
check("lol 역할·티어 칩 카운트(074-B 포지션 제거)", "<small>' + rn + '</small>" in lol and "<small>' + tn + '</small>" in lol and 'id="pos-filters"' not in lol)
check("lol 정렬 칩-셀렉트 동기화", "sel.value = v" in lol and "renderFilters(); renderChampGrid()" in lol)
check("lol 도감 지표 정렬 매핑",
      "{diff:'difficulty',atk:'attack',def:'defense',mag:'magic'}" in lol)
check("lol 도감 티어 배지", "esc(has.tier)+' 티어 · 상세</span>'" in lol)
check("lol 챔피언 24명 전원 점수·1순위 증강(067-A 확장)",
      len(ldata["champs"]) == 24 and all(c["bestAug"] and c["augScores"] for c in ldata["champs"]))

# ---------- 글자 하한 ----------
for name, src in (("tft", tft), ("lol", lol)):
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer_065(src))]
    check(f"{name} 065-B 글자 하한 11.5px (최소 {min(sizes) if sizes else '-'})",
          bool(sizes) and min(sizes) >= 11.5)

# ---------- 순수 로직 실행 (node) ----------
node = shutil.which("node")
if not node:
    print("SKIP node 없음 — 정렬·필터 로직 실행 검증 생략")
else:
    tft_js = """
const D = %s;
let state = {trait:'전체', tier:'전체', tempo:'전체', q:'', sort:'tier'};
%s
%s
const out = {};
out.tierFirst = decks()[0].name;
state.sort='top4'; out.top4 = decks().map(d=>parseFloat(d.stats.top4));
state.sort='pick'; out.pick = decks().map(d=>parseFloat(d.stats.pick));
state.sort='avg'; out.avg = decks().map(d=>parseFloat(d.stats.avg));
state.sort='tier'; state.tempo='리롤'; out.reroll = decks().length;
state.tempo='전체'; state.tier='A'; out.tierA = decks().length;
state.tier='전체'; state.q='키아나'; out.search = decks().map(d=>d.name);
state.q='없는덱xyz'; out.empty = decks().length;
console.log(JSON.stringify(out));
""" % (json.dumps({"decks": decks}, ensure_ascii=False),
       extract_fn(tft, "deckNum"), extract_fn(tft, "decks"))
    r = subprocess.run([node, "-e", tft_js], capture_output=True, text=True)
    check("tft 로직 실행", r.returncode == 0)
    if r.returncode == 0:
        o = json.loads(r.stdout)
        check("tft 티어순 1위 = S 최저 평균 등수 덱",
              o["tierFirst"] == min((d for d in decks if d["tier"] == "S"),
                                     key=lambda d: float(d["stats"]["avg"]))["name"])
        check("tft 순방률순 내림차순", o["top4"] == sorted(o["top4"], reverse=True))
        check("tft 픽률순 내림차순", o["pick"] == sorted(o["pick"], reverse=True))
        check("tft 평균 등수순 오름차순", o["avg"] == sorted(o["avg"]))
        check("tft 운영 필터 리롤 5덱", o["reroll"] == 5)
        check("tft 티어 필터 A 6덱", o["tierA"] == 6)
        check("tft 검색 캐리명 매칭", o["search"] == ["True Damage 키아나 리롤"])
        check("tft 검색 무결과 0", o["empty"] == 0)

    lol_js = """
const D = %s;
let state = {sort:'score'};
%s
%s
%s
const byScore = sortChamps(D.champs.slice()).map(c=>champScore(c));
state.sort='name';
const byName = sortChamps(D.champs.slice()).map(c=>c.name);
state.sort='tier';
const byTier = sortChamps(D.champs.slice()).map(c=>c.tier);
console.log(JSON.stringify({byScore, byName, byTier}));
""" % (json.dumps({"champs": ldata["champs"]}, ensure_ascii=False),
       extract_fn(lol, "champScore"), extract_fn(lol, "tierRank"),
       extract_fn(lol, "sortChamps"))
    r = subprocess.run([node, "-e", lol_js], capture_output=True, text=True)
    check("lol 로직 실행", r.returncode == 0)
    if r.returncode == 0:
        o = json.loads(r.stdout)
        check("lol 점수순 내림차순", o["byScore"] == sorted(o["byScore"], reverse=True))
        check("lol 이름순 정렬", o["byName"] == sorted(o["byName"]))
        rank = {"S+": 0, "S": 1, "A": 2}
        check("lol 추천순 티어 순서", [rank[t] for t in o["byTier"]]
              == sorted(rank[t] for t in o["byTier"]))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
