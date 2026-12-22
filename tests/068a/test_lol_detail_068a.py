#!/usr/bin/env python3
"""068-A LoL 챔피언 상세 대개선 회귀 테스트 (오프라인).

- 핵심 지표 KPI·한눈 칩·스킬 표(P/Q/W/E/R+선마)·빌드 경로(시작→1→2→3코어)·
  룬/소환사 주문 실제 아이콘(Data Dragon)·증강 등급/이유·카운터 상성 바 렌더 문자열 존재.
- 수치 날조 금지: 순위·상성 바는 기존 편집 티어·평가 점수에서만 계산하고,
  보정 바는 기존 보정치(미확인 포함) 그대로. 승률 수치 표기 없음, 편집 추천 명시 유지.
- 룬 핵심/경로·소환사 주문 아이콘 맵이 상세 24명 데이터의 모든 값을 커버.
- 068-A CSS 레이어 글자 하한 11.5px, 모바일 1열/2열 전환.
"""
import json
import re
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


lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
data = json.loads(re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', lol, re.S).group(1))
champs = data["champs"]
check("상세 챔피언 24명 유지", len(champs) == 24)

# 아이콘 맵 커버리지: 데이터에 있는 룬/경로/주문 값이 전부 맵 키에 있어야 한다
def map_keys(var):
    m = re.search(r"var " + var + r" = \{(.*?)\n  \};", lol, re.S)
    return set(re.findall(r"'([^']+)':", m.group(1))) if m else set()


check("핵심 룬 아이콘 맵 전원 커버", {c["runes"]["key"] for c in champs} <= map_keys("RUNE_KEY_ICON"))
check("룬 경로 아이콘 맵 전원 커버",
      {c["runes"]["pri"] for c in champs} | {c["runes"]["sec"] for c in champs} <= map_keys("RUNE_PATH_ICON"))
check("소환사 주문 아이콘 맵 전원 커버",
      {s for c in champs for s in c["summoners"]} <= map_keys("SUMMONER_ICON"))
check("아이콘은 Data Dragon 실제 경로+실패 대체(data-fb)",
      "perk-images/Styles/7201_Precision.png" in lol
      and "https://ddragon.leagueoflegends.com/cdn/img/" in lol
      and "'/img/spell/' + key + '.png'" in lol
      and 'data-fb="' in lol)

check("KPI 한눈에(티어·순위·평가 바·1순위 증강·핵심 룬)", all(s in lol for s in (
    "개요 · 핵심 지표", "d68-kpi", "명 중 ", "위 · 티어·평가 순",
    "상위 추천 증강 3개 평균 · 실경기 승률 아님", "1순위 증강(편집)", "핵심 룬(편집)")))
check("한눈 칩(포지션·선마·보정·주의 카운터)", all(s in lol for s in (
    "d68-glance", "스킬 선마", "칼바람 보정", "주의 카운터")))
check("스킬 표(P/Q/W/E/R 아이콘+선마 우선순위)", all(s in lol for s in (
    "function d68SkillTable", "d68-skill", "선마", "두 번째", "세 번째",
    "찍을 때마다", "패시브", "d68-order")))
check("빌드 경로 타임라인(시작→1→2→3코어 가변)", all(s in lol for s in (
    "function d68BuildPath", "d68-path", "시작 아이템", "1코어", "2코어", "3코어 · 가변",
    "빌드 변형", "fc-items")))
check("룬 아이콘 레이아웃(핵심 큰 아이콘+주/보조+주문)", all(s in lol for s in (
    "function d68RuneHtml", "d68-rune-main", "주 룬", "보조 룬", "소환사 주문")))
check("증강 등급 칩+이유 첫 문장", all(s in lol for s in (
    "d68-grade", "a-why", "gradeOf(augTop[a][1])", "firstSentence(c.augWhy")))
check("카운터 상성 바(평가 점수 차이·편집 명시)", all(s in lol for s in (
    "function d68CounterBar", "ct-bar", "바 = NEXA 평가 점수 차이(편집)",
    "상성 바는 두 챔피언의 NEXA 평가 점수 차이")))
check("보정 양방향 바(데이터 없으면 숨김·±20 스케일, 074-B)", all(s in lol for s in (
    "function d68ModRow", "d68-dbar", "d68ModRow('가하는 피해', c.mod.dealt, false)", "바는 ±20 기준"))
    and ">보정 미확인<" not in lol)
check("편집 추천·실경기 아님 명시 유지", all(s in lol for s in (
    "패치 26.24 기준 NEXA 편집 추천이며 실경기 승률이 아닙니다",
    "실경기 승률·표본 아님")))
check("승률 수치 날조 없음", not re.search(r"승률\s*\d", lol.split("068-A 챔피언 상세 대개선")[1].split("</style>")[0])
      and "winRate" not in lol)

# 068-A CSS 레이어 글자 하한·모바일 전환
i = lol.index("068-A 챔피언 상세 대개선")
layer = lol[i:lol.index("</style>", i)]
sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
check("068-A CSS 글자 하한 11.5px", sizes and min(sizes) >= 11.5)
check("068-A CSS 모바일 전환(KPI 2열·룬/보정 1열·minmax(0,1fr))",
      "grid-template-columns: repeat(2, minmax(0,1fr))" in layer
      and ".d68-rune { grid-template-columns: minmax(0,1fr); }" in layer
      and "overflow-wrap: anywhere" in layer)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
