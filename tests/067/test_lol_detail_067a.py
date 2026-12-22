#!/usr/bin/env python3
"""067-A LoL 챔피언 상세 확장 회귀 테스트 (오프라인).

- 상세 챔피언 24명 이상(기존 12 + 신규 12), 전원 빌드(시작/코어 3종/상황)·룬·
  스킬 순서·카운터(어려움/수월 각 3, 풀 안 id)·증바람 팁 보유.
- 수치 날조 금지: 신규 12명 칼바람 보정치는 null(미확인 표기), 편집 추천·패치 26.24 명시.
- 12 하드코딩 문구(12챔피언 등) 잔존 없음, i18n·image-registry 동기화.
- 067-A CSS 레이어 글자 하한 11.5px, 모달 렌더 문자열 존재.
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
ids = [c["id"] for c in champs]
idset = set(ids)
NEW = ["MissFortune", "Caitlyn", "Veigar", "Karthus", "Ziggs", "Varus",
       "Katarina", "Yasuo", "Teemo", "Seraphine", "Blitzcrank", "Amumu"]

check("상세 챔피언 24명 이상", len(champs) >= 24)
check("신규 12명 전원 포함", all(i in idset for i in NEW))
check("챔피언 id 중복 없음", len(ids) == len(idset))
check("전원 시작 아이템 2개 이상", all(len(c.get("startItems") or []) >= 2 for c in champs))
check("전원 코어 빌드 3종×3아이템", all(
    set(c["builds"]) == {"base", "jewel", "haste"}
    and all(len(b["items"]) == 3 and b["label"] for b in c["builds"].values()) for c in champs))
check("전원 상황별 아이템 3개(조건+아이템)", all(
    len(c.get("situational") or []) == 3
    and all(s["when"] and s["item"]["name"] and s["item"]["img"] for s in c["situational"]) for c in champs))
check("전원 룬·소환사 주문", all(
    (c.get("runes") or {}).get("key") and c["runes"].get("pri") and c["runes"].get("sec")
    and len(c.get("summoners") or []) == 2 for c in champs))
check("전원 스킬 순서 Q/W/E 순열+26.24 편집 추천 표기", all(
    sorted((c.get("skillOrder") or {}).get("order") or []) == ["E", "Q", "W"]
    and "26.24" in c["skillOrder"]["note"] and "편집 추천" in c["skillOrder"]["note"] for c in champs))
check("전원 증바람 팁", all(len(c.get("mayhemTip") or "") >= 30 for c in champs))
check("전원 카운터 어려움/수월 각 3·풀 안·자기 제외·근거", all(
    len(c["counters"][k]) == 3
    and all(r["id"] in idset and r["id"] != c["id"] and r["why"] for r in c["counters"][k])
    for c in champs for k in ("hard", "easy")))
check("전원 패시브+QWER 스펠 이미지", all(
    c["passive"]["name"] and c["passive"]["img"].startswith("https://ddragon.leagueoflegends.com/")
    and [s["key"] for s in c["spells"]] == ["Q", "W", "E", "R"]
    and all(s["name"] and s["img"].startswith("https://ddragon.leagueoflegends.com/") for s in c["spells"])
    for c in champs))
check("전원 1순위 증강이 평가 목록 안", all(c["bestAug"] in c["augScores"] for c in champs))
check("신규 12명 보정치 날조 없음(null=미확인)", all(
    c["mod"] == {"dealt": None, "taken": None, "haste": None, "heal": None}
    and c["nerf"] == "보정 미확인" for c in champs if c["id"] in NEW))
check("편집 추천·패치 26.24 명시(dataChecked)", "NEXA 편집 추천" in data["dataChecked"]["note"]
      and "26.24" in data["dataChecked"]["note"] and "24챔피언" in data["dataChecked"]["note"]
      and "미확인" in data["dataChecked"]["note"])
check("12챔피언 하드코딩 잔존 없음", "12챔피언" not in lol and "챔피언 12명" not in lol)
check("24챔피언 문구 동기화", lol.count("24챔피언") >= 5 and 'id="kpi-champs">24<' in lol)
check("모달 렌더: 스킬 순서·증바람 팁·시작/상황·보정 숨김(074-B)", all(s in lol for s in (
    "스킬 순서", "증바람 팁 · NEXA 편집 추천", "시작 아이템", "상황별 아이템",
    "d68ModRow('가하는 피해', c.mod.dealt, false)", "패치 26.24 기준 NEXA 편집 추천"))
    and ">보정 미확인<" not in lol)

i18n = (ROOT / "data/i18n.json").read_text(encoding="utf-8")
check("i18n 24챔피언 동기화", "증바람 24챔피언 빌드" in i18n and "12챔피언" not in i18n
      and "24 Mayhem champion builds" in i18n)
reg = json.loads((ROOT / "data/image-registry.json").read_text(encoding="utf-8"))
lol_reg = reg["games"]["lol"]
used_items = {i["img"] for c in champs for b in c["builds"].values() for i in b["items"]}
used_items |= {i["img"] for c in champs for i in c["startItems"]}
used_items |= {s["item"]["img"] for c in champs for s in c["situational"]}
check("image-registry lol 카운트 동기화", lol_reg["counts"] == {
    "targets": len(champs), "target_kind": "champion", "items": len(used_items),
    "skills": len(champs) * 5, "augments": 83})

# 067-A CSS 레이어 글자 하한
i = lol.index("067-A 챔피언 상세 확장")
layer = lol[i:lol.index("</style>", i)]
sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
check("067-A CSS 글자 하한 11.5px", sizes and min(sizes) >= 11.5)
check("067-A CSS 모바일 줄바꿈(flex-wrap·overflow-wrap)",
      "flex-wrap: wrap" in layer and "overflow-wrap: anywhere" in layer and "min-width: 0" in layer)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
