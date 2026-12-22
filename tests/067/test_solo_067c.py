#!/usr/bin/env python3
"""067-C 솔로 전 포지션 확장 회귀 테스트 (오프라인).

- 탑/정글/미드/원딜/서폿 5포지션 필터, 포지션별 추천 8~10명.
- 탑만 LOL.PS 실측(PS·승률·픽률·밴율·표본), 그 외는 수치 없이
  'NEXA 편집 추천 티어'로 구분 표기 (승률·픽률 날조 금지).
- 전 행 카운터·한줄 팁·상세 연결(12챔피언 풀=모달, 그 외=도감 상세),
  검색·정렬·카운트·해시 딥링크 유지.
- 067-C CSS 글자 하한 11.5px, 모바일 오버플로 가드(minmax(0,1fr)·wrap).
- 순수 로직(soloList·soloSortRows·soloSortValid)은 node로 실제 실행.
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


lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
apps = (ROOT / "data/apps.json").read_text(encoding="utf-8")
ldata = json.loads(re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', lol, re.S).group(1))

# ---------- 포지션 필터 구조 ----------
for pos, label in (("top", "탑"), ("jungle", "정글"), ("mid", "미드"),
                   ("adc", "원딜"), ("support", "서폿")):
    check(f"chip {pos}", f'data-solo-pos="{pos}"' in lol
          and f"onclick=\"setSoloPos('{pos}')\"" in lol and label in lol)
check("pos bar aria", 'aria-label="솔로 랭크 포지션 필터"' in lol)
check("chip source labels", "10 · 실측" in lol and lol.count("9 · 편집") == 4)
for marker in ('id="solo-title"', 'id="solo-hint"', 'id="solo-source-note"',
               'id="solo-filter-hint"', 'id="solo-head"', 'id="solo-data-note"',
               'id="solo-q"', 'id="solo-sort"', 'id="solo-count"', 'id="solo-reset"',
               "window.setSoloPos", "window.openSoloDetail", "window.resetSoloFilters"):
    check(f"marker {marker}", marker in lol)
check("tab label 협곡 솔로 랭크 (074-A)", "협곡 <small>솔로 랭크</small>" in lol)
check("hash pos deep link", "parts.push('pos-' + state.soloPos)" in lol
      and "'top', 'jungle', 'mid', 'adc', 'support'" in lol)

# ---------- 실측/편집 구분 표기 ----------
check("measured badge", "solo-source is-measured" in lol and ">실측</span>" in lol)
check("edit badge label", "NEXA 편집 추천 티어" in lol and "solo-source is-edit" in lol)
check("edit no-numbers notice", "실측 승률·픽률을 수집하지 않아" in lol
      and "수치를 표시하지 않습니다" in lol and "실측 수치 없음" in lol)
check("edit sort options", "편집 추천순" in lol and "티어순" in lol)
check("measured sort options kept", all(x in lol for x in ("PS 점수순", "승률순", "픽률순", "밴율순", "이름순")))

# ---------- 검색·정렬·카운트 유지 ----------
check("search listener", "document.getElementById('solo-q').addEventListener" in lol)
check("search covers counter/tip", "[r.name, r.id, meta.label, r.tier || '', r.counter, r.tip]" in lol)
check("count per position", "count.textContent = meta.label + ' ' + list.length + '/' + all.length + '명'" in lol)
check("sort applied", "soloSortRows(all.filter" in lol)
check("reset clears pos/q/sort", "state.soloQ = ''; state.soloSort = 'ps'; state.soloPos = 'top';" in lol)

# ---------- 상세 연결 ----------
check("detail pool modal", "if (byId(id)) { openModal(id, opener); return; }" in lol)
check("detail roster fallback", "pendingRosterId = id;" in lol and "setTab('roster')" in lol
      and "openRosterDetail(pid)" in lol)
check("row detail labels", "빌드·룬·카운터 상세 보기" in lol and "챔피언 도감 상세 보기" in lol)
check("counter/tip rendered", "solo-counter" in lol and "solo-tip" in lol and "<b>카운터</b>" in lol)

# ---------- CSS 하한·오버플로 ----------
i = lol.index("067-C 솔로 전 포지션")
layer = lol[i:lol.index("</style>", i)]
check("067-C CSS font floor 11.5", all(float(x) >= 11.5 for x in re.findall(r"font-size:\s*([\d.]+)px", layer)))
check("edit row minmax guard", ".srow.is-edit { grid-template-columns: 26px 38px minmax(0,1fr) 92px; }" in layer)
check("pos bar wraps", ".solo-pos-bar { display: flex; flex-wrap: wrap;" in layer)
check("main min-width 0", ".srow .solo-main { min-width: 0; }" in layer)
check("mobile edit row", "@media (max-width: 760px)" in layer and "minmax(0,1fr) 74px" in layer)

# ---------- 데이터: 탑 실측 유지 ----------
check("top measured 10", len(ldata["solo"]) == 10
      and all(all(k in r for k in ("ps", "win", "pick", "ban", "n")) for r in ldata["solo"]))

# ---------- 데이터: 편집 포지션 (수치 날조 금지) ----------
block = lol[lol.index("/*067-C SOLO_EDIT_START*/"):lol.index("/*067-C SOLO_EDIT_END*/")]
check("edit block no percent", "%" not in block)
check("edit block no measured keys",
      not re.search(r"\b(win|pick|ban|ps|n)\s*:", block.split("var SOLO_EDIT")[1]))

# ---------- node 순수 로직 ----------
node = shutil.which("node")
if node:
    js = f"""
const D = {{ solo: {json.dumps(ldata["solo"], ensure_ascii=False)}, cdn: {json.dumps(ldata["cdn"])} }};
{block}
{extract_fn(lol, 'pctNum')}
{extract_fn(lol, 'soloPosMeta')}
{extract_fn(lol, 'soloList')}
{extract_fn(lol, 'soloTierRank')}
{extract_fn(lol, 'soloSortRows')}
{extract_fn(lol, 'soloSortValid')}
const pos = ['top','jungle','mid','adc','support'];
const lists = {{}}; pos.forEach(p => lists[p] = soloList(p));
const out = {{
  counts: pos.map(p => lists[p].length),
  measured: pos.map(p => lists[p].every(r => r.measured)),
  editHasMeasured: ['jungle','mid','adc','support'].some(p =>
    lists[p].some(r => 'win' in r || 'pick' in r || 'ban' in r || 'ps' in r || 'n' in r)),
  allCounterTip: pos.every(p => lists[p].every(r => r.counter && r.tip)),
  editTiers: ['jungle','mid','adc','support'].map(p => lists[p].map(r => r.tier).join('')),
  uniqueIds: pos.every(p => new Set(lists[p].map(r => r.id)).size === lists[p].length),
  squares: ['jungle','mid','adc','support'].every(p =>
    lists[p].every(r => r.square === D.cdn + '/img/champion/' + r.id + '.png')),
  winFirst: soloSortRows(lists.top, 'win')[0].name,
  pickFirst: soloSortRows(lists.top, 'pick')[0].name,
  psFirst: soloSortRows(lists.top, 'ps')[0].name,
  tierFirst3: soloSortRows(lists.jungle, 'tier').slice(0,3).map(r => r.tier),
  nameSorted: (() => {{ const n = soloSortRows(lists.mid, 'name').map(r => r.name);
    return JSON.stringify(n) === JSON.stringify(n.slice().sort((a,b) => a.localeCompare(b,'ko'))); }})(),
  valid: [soloSortValid('jungle','win'), soloSortValid('jungle','tier'),
          soloSortValid('top','tier'), soloSortValid('top','win'),
          soloSortValid('adc','name'), soloSortValid('nope','ps')],
  fallbackPos: soloPosMeta('nope').key,
}};
console.log(JSON.stringify(out));
"""
    r = subprocess.run([node, "-e", js], capture_output=True, text=True)
    check("node solo runs", r.returncode == 0)
    if r.returncode == 0:
        o = json.loads(r.stdout)
        check("counts 10/9/9/9/9 (8~10)", o["counts"] == [10, 9, 9, 9, 9])
        check("only top measured", o["measured"] == [True, False, False, False, False])
        check("edit rows have no measured fields", o["editHasMeasured"] is False)
        check("all rows counter+tip", o["allCounterTip"] is True)
        check("edit tiers S/A/B", o["editTiers"] == ["SSSAAABBB"] * 3 + ["SSAAABBBB"])
        check("unique ids per position", o["uniqueIds"] is True)
        check("edit squares from cdn", o["squares"] is True)
        check("top sort win/pick/ps first",
              (o["winFirst"], o["pickFirst"], o["psFirst"]) == ("워윅", "잭스", "갱플랭크"))
        check("tier sort S first", o["tierFirst3"] == ["S", "S", "S"])
        check("name sort ko", o["nameSorted"] is True)
        check("sort validity by position", o["valid"] == [False, True, False, True, True, True])
        check("unknown pos falls back top", o["fallbackPos"] == "top")
    else:
        print(r.stderr[:2000])
else:
    print("SKIP node logic (node 없음)")

# ---------- 검색 인덱스 라벨 ----------
check("apps solo label", "솔로 전 포지션 추천" in apps)
check("apps aliases positions", all(f'"{x}"' in apps for x in ("정글", "미드", "원딜", "서폿")))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
