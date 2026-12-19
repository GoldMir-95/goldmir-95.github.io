#!/usr/bin/env python3
"""홈 카드/검색 라벨 TFT 과거 표기 + LoL 빌드 별칭 검증.
실행: python3 tests/035/home-label/test_home_label.py [data_dir]
data_dir 기본값은 repo 루트 기준 data/ (테스트 위치에서 역산)."""
import json, sys
from pathlib import Path

if len(sys.argv) > 1:
    data = Path(sys.argv[1])
else:
    data = Path(__file__).resolve().parents[3] / "data"

apps = json.loads((data / "apps.json").read_text(encoding="utf-8"))["apps"]
i18n = json.loads((data / "i18n.json").read_text(encoding="utf-8"))
# i18n 구조: 최상위 dict 안에 키가 있거나 'strings' 아래일 수 있음
strings = i18n.get("strings", i18n)

fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

# TFT 도구 라벨 (홈/검색 표시)
tft_tool = next(t for t in apps["tft"]["tools"] if t["href"] == "#tab-decks")
check("apps tft 라벨 과거 표기", "19.1" in tft_tool["label"]["ko"] and "과거" in tft_tool["label"]["ko"])
check("apps tft 라벨에 메타 덱 없음", "메타 덱" not in tft_tool["label"]["ko"])
for alias in ["메타 덱", "덱 티어", "메타덱"]:
    check(f"apps tft 검색 별칭 '{alias}' 유지", alias in tft_tool["aliases"])

# i18n 표시 문자열
for key in ["hub.tft.card", "hub.tft.mod.decks", "hub.tool.tft-decks.title",
            "hub.tool.tft-decks.short", "hub.pop.feat.tft"]:
    ko = strings[key]["ko"]
    check(f"i18n {key} 과거 표기", "19.1" in ko and "과거" in ko and "메타 덱" not in ko)
check("i18n tft-decks desc 현재 패치 명시",
      "19.2" in strings["hub.tool.tft-decks.desc"]["ko"])

# LoL 빌드 별칭 (증바람 도구 = lol-build와 같은 #tab-mayhem)
lol_tool = next(t for t in apps["lol"]["tools"] if t["href"] == "#tab-mayhem")
for alias in ["빌드", "템트리", "챔피언 빌드", "코어"]:
    check(f"apps lol 검색 별칭 '{alias}'", alias in lol_tool["aliases"])

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
